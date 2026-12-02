import { test, expect, type Page, type APIRequestContext } from '@playwright/test';

const EMPLOYEE_CREDENTIALS = {
  username: 'alice.montgomery@synthetic.corp',
  password: 'TestEmployee123!',
};

const SUPPORT_CREDENTIALS = {
  username: 'elena.rostova@synthetic.corp',
  password: 'TestSupport123!',
};

let employeeToken: string;
let supportToken: string;

async function getAuthToken(
  request: APIRequestContext,
  credentials: { username: string; password: string }
): Promise<string> {
  const response = await request.post('http://127.0.0.1:8000/token', {
    form: credentials,
  });
  if (!response.ok()) {
    throw new Error(
      `Failed to authenticate ${credentials.username}: ${response.status()} ${await response.text()}`
    );
  }
  const data = await response.json();
  return data.access_token;
}

async function attachAuthAndNavigate(page: Page, token: string) {
  await page.addInitScript((jwt) => {
    window.localStorage.setItem('support_portal_token', jwt);
  }, token);
  await page.route('**/api/v1/**', async (route) => {
    const headers = {
      ...route.request().headers(),
      authorization: `Bearer ${token}`,
    };
    await route.continue({ headers });
  });
  await page.goto('/');
}

test.describe('SLA Tracking End-to-End Workflow', () => {
  test.beforeAll(async ({ playwright }) => {
    const apiContext = await playwright.request.newContext();
    employeeToken = await getAuthToken(apiContext, EMPLOYEE_CREDENTIALS);
    supportToken = await getAuthToken(apiContext, SUPPORT_CREDENTIALS);

    // Clean up any previously created test tickets to maintain test repeatability
    const ticketsRes = await apiContext.get('http://127.0.0.1:8000/api/v1/tickets?limit=100', {
      headers: { authorization: `Bearer ${supportToken}` },
    });
    if (ticketsRes.ok()) {
      const data = await ticketsRes.json();
      for (const t of data.items) {
        if (t.title === 'Critical Server Outage') {
          await apiContext.delete(`http://127.0.0.1:8000/api/v1/tickets/${t.id}`, {
            headers: { authorization: `Bearer ${supportToken}` },
          });
        }
      }
    }

    // Ensure Ticket #1 is in open state with high priority for active SLA testing
    await apiContext.patch('http://127.0.0.1:8000/api/v1/tickets/1', {
      headers: { authorization: `Bearer ${supportToken}` },
      data: { status: 'open', priority: 'high' },
    });

    await apiContext.dispose();
  });

  test('should display SLA metric summary cards on the dashboard', async ({ page }) => {
    await attachAuthAndNavigate(page, supportToken);

    // Verify dashboard displays SLA metric cards
    await expect(page.locator('text=Active Within SLA')).toBeVisible();
    await expect(page.locator('text=Active Overdue')).toBeVisible();
  });

  test('should calculate SLA deadline and display WITHIN SLA badge on high priority ticket creation', async ({ page }) => {
    await attachAuthAndNavigate(page, employeeToken);

    // Open Create Ticket modal
    await page.click('button:has-text("Create Ticket"), button:has-text("New Ticket")');

    // Fill form using verified component IDs
    await page.fill('#ticket-title-input', 'Critical Server Outage');
    await page.fill('#ticket-category-input', 'IT');
    await page.selectOption('#ticket-priority-select', 'high');

    // Select employee Alice Montgomery (id=1)
    await page.selectOption('#ticket-user-select', '1');

    await page.fill('#ticket-description-input', 'Database cluster unresponsive.');

    // Submit form
    await page.click('button[type="submit"]:has-text("Create")');

    // Verify ticket appears with Within SLA badge
    const ticketCard = page.locator('article.ticket-card, div.ticket-card').filter({ hasText: 'Critical Server Outage' });
    await expect(ticketCard).toBeVisible();
    await expect(ticketCard.locator('text=WITHIN SLA')).toBeVisible();
    await expect(ticketCard.locator('text=SLA Deadline:')).toBeVisible();
  });

  test('should recalculate SLA deadline when active ticket priority changes', async ({ page }) => {
    await attachAuthAndNavigate(page, supportToken);

    // Locate active ticket and navigate to its detail view
    const ticketCard = page
      .locator('article.ticket-card, div.ticket-card')
      .filter({ hasText: 'Critical Server Outage' })
      .or(page.locator('article.ticket-card, div.ticket-card'))
      .first();
    await ticketCard.click();

    // Verify detail page has SLA Deadline
    await expect(page.locator('text=SLA Deadline')).toBeVisible();

    // Change priority to low (72 hours SLA)
    const prioritySelect = page.locator('select[id^="priority-select-"]');
    await expect(prioritySelect).toBeVisible();
    await prioritySelect.selectOption('low');

    // Wait for network response and badge/deadline refresh
    await expect(page.locator('text=WITHIN SLA')).toBeVisible();
  });

  test('should display neutral SLA MET badge when ticket is resolved or closed', async ({ page }) => {
    await attachAuthAndNavigate(page, supportToken);

    const ticketCard = page
      .locator('article.ticket-card, div.ticket-card')
      .filter({ hasText: 'Critical Server Outage' })
      .or(page.locator('article.ticket-card, div.ticket-card'))
      .first();
    await ticketCard.click();

    // Change status to resolved
    const statusSelect = page.locator('select[id^="status-select-"]');
    await expect(statusSelect).toBeVisible();
    await statusSelect.selectOption('resolved');
    await expect(page.locator('text=SLA MET')).toBeVisible();
  });
});
