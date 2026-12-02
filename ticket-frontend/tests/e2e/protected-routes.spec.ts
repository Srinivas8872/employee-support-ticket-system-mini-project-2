import { test, expect, type Page } from '@playwright/test';

interface SyntheticEmployee {
  name: string;
  email: string;
  password: string;
}

async function registerEmployeeViaUi(
  page: Page,
  employee: SyntheticEmployee,
  label: string
): Promise<void> {
  await page.click('#switch-to-register-button');
  await page.fill('#register-name-input', employee.name);
  await page.fill('#register-email-input', employee.email);
  await page.fill('#register-password-input', employee.password);
  await page.fill('#register-confirm-password-input', employee.password);
  await page.click('#register-submit-button');

  await expect(
    page.getByRole('heading', { name: 'Support Tickets Dashboard' }),
    `${label} registration should complete and auto-login to the dashboard`
  ).toBeVisible({ timeout: 15000 });
  await expect(page.locator('#user-display-name')).toHaveText(employee.name);
  await expect(page.locator('#user-role-badge')).toHaveText('Employee');
}

test.describe('Protected Routes, Session Recovery & Cross-User Isolation', () => {
  test('1. Unauthenticated deep link to a ticket URL renders login and hides ticket details', async ({ page }) => {
    await page.goto('/?ticketId=1');

    await expect(
      page.locator('#login-email-input'),
      'Unauthenticated deep link should render the login email input'
    ).toBeVisible();
    await expect(page.locator('#login-password-input')).toBeVisible();
    await expect(page.locator('#login-submit-button')).toBeVisible();

    await expect(
      page.locator('#ticket-detail-title'),
      'Protected ticket title must not be exposed to unauthenticated users'
    ).toHaveCount(0);
    await expect(page.getByText('Ticket #1', { exact: true })).toHaveCount(0);
  });

  test('2. Invalid JWT triggers 401, clears session storage, and returns to login', async ({ page }) => {
    const toBase64Url = (obj: Record<string, unknown>): string =>
      btoa(JSON.stringify(obj)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    const header = toBase64Url({ alg: 'HS256', typ: 'JWT' });
    const payload = toBase64Url({ sub: '1', exp: Math.floor(Date.now() / 1000) + 3600 });
    const invalidJwt = `${header}.${payload}.invalid_signature_token`;

    // Initialize origin storage cleanly before navigating to protected route
    await page.goto('/');
    await page.evaluate((token) => {
      localStorage.setItem('support_portal_token', token);
      localStorage.removeItem('support_portal_user');
    }, invalidJwt);

    const unauthorizedResponsePromise = page.waitForResponse(
      (response) => response.url().includes('/api/v1/tickets/1') && response.status() === 401
    );

    await page.goto('/?ticketId=1');

    const unauthorizedResponse = await unauthorizedResponsePromise;
    expect(unauthorizedResponse.status(), 'Backend must reject forged JWT with HTTP 401').toBe(401);

    await expect(
      page.locator('#login-email-input'),
      'HTTP 401 handler should clear session and display login screen'
    ).toBeVisible();
    await expect(page.locator('#ticket-detail-title')).toHaveCount(0);

    const storedToken = await page.evaluate(() => localStorage.getItem('support_portal_token'));
    const storedUser = await page.evaluate(() => localStorage.getItem('support_portal_user'));
    expect(storedToken, 'support_portal_token should be removed after 401').toBeNull();
    expect(storedUser, 'support_portal_user should be removed after 401').toBeNull();
  });

  test('3. Employee B is denied access when opening Employee A ticket URL directly', async ({ page }) => {
    const runId = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const empA = {
      name: `Employee A ${runId}`,
      email: `e2e.emp.a.${runId}@synthetic.corp`,
      password: 'ProtectedRoute!A2026',
    };
    const empB = {
      name: `Employee B ${runId}`,
      email: `e2e.emp.b.${runId}@synthetic.corp`,
      password: 'ProtectedRoute!B2026',
    };
    const privateTicketTitle = `Confidential Ticket ${runId}`;

    // Register Employee A through the UI
    await page.goto('/');
    await registerEmployeeViaUi(page, empA, 'Employee A');

    // Employee A creates a private ticket
    await page.getByRole('button', { name: '+ Create Ticket' }).click();
    const createForm = page.locator('form[aria-label="Create support ticket form"]');
    await expect(createForm).toBeVisible();

    await page.fill('#ticket-title-input', privateTicketTitle);
    await page.fill('#ticket-description-input', 'Private issue belonging only to Employee A.');

    const userSelect = page.locator('#ticket-user-select');
    const empAOption = userSelect.locator('option', { hasText: empA.email });
    await expect(empAOption).toHaveCount(1);
    const empAValue = await empAOption.getAttribute('value');
    expect(empAValue).toBeTruthy();
    await userSelect.selectOption(empAValue!);

    await page.fill('#ticket-category-input', 'Security');
    await page.selectOption('#ticket-priority-select', 'high');
    await createForm.locator('button[type="submit"]').click();

    const createdCard = page.locator('article.ticket-card').filter({ hasText: privateTicketTitle });
    await expect(createdCard).toBeVisible();

    // Open ticket detail to obtain the actual persisted ticket ID from the URL
    await createdCard.getByRole('button', { name: /View Details/i }).click();
    await expect(page.locator('#ticket-detail-title')).toHaveText(privateTicketTitle);

    const createdTicketId = new URL(page.url()).searchParams.get('ticketId');
    expect(createdTicketId, 'Created ticket URL must include numeric ticketId').toMatch(/^\d+$/);

    // Return to dashboard and sign out Employee A
    await page.getByRole('button', { name: /Back to Tickets/i }).click();
    await page.click('#user-logout-button');
    await expect(page.locator('#login-email-input')).toBeVisible();

    // Register and sign in as Employee B through the UI
    await registerEmployeeViaUi(page, empB, 'Employee B');
    await expect(
      page.locator('article.ticket-card').filter({ hasText: privateTicketTitle }),
      'Employee B dashboard must not display Employee A ticket'
    ).toHaveCount(0);

    // Employee B attempts to open Employee A's ticket directly via deep link
    const forbiddenResponsePromise = page.waitForResponse(
      (response) =>
        response.url().includes(`/api/v1/tickets/${createdTicketId}`) && response.status() === 403
    );

    await page.goto(`/?ticketId=${createdTicketId}`);

    const forbiddenResponse = await forbiddenResponsePromise;
    expect(forbiddenResponse.status(), 'Cross-user ticket request must return HTTP 403').toBe(403);

    const errorAlert = page.locator('[role="alert"]');
    await expect(errorAlert, 'User-facing error alert should be shown on 403').toBeVisible();
    await expect(errorAlert).toContainText('Unable to open ticket');
    await expect(errorAlert).toContainText('You do not have permission to access this ticket');
    await expect(
      page.locator('#ticket-detail-title'),
      'Protected ticket details must not render after 403'
    ).toHaveCount(0);
  });
});
