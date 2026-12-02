import { test, expect, type Page } from '@playwright/test';

interface CreateTicketInput {
  title: string;
  description: string;
  category: string;
  priority: 'low' | 'medium' | 'high';
  requesterEmail: string;
}

async function createTicketViaUi(page: Page, input: CreateTicketInput): Promise<void> {
  await page.getByRole('button', { name: '+ Create Ticket' }).click();
  const createForm = page.locator('form[aria-label="Create support ticket form"]');
  await expect(createForm, 'Create ticket modal form should open').toBeVisible();

  await page.fill('#ticket-title-input', input.title);
  await page.fill('#ticket-description-input', input.description);

  const userSelect = page.locator('#ticket-user-select');
  await expect(userSelect, 'Requester dropdown should load registered users').toBeVisible();
  const matchingOption = userSelect.locator('option', { hasText: input.requesterEmail });
  await expect(matchingOption).toHaveCount(1);
  const optionValue = await matchingOption.getAttribute('value');
  expect(optionValue, 'Requester option value should be populated').toBeTruthy();
  await userSelect.selectOption(optionValue!);

  await page.fill('#ticket-category-input', input.category);
  await page.selectOption('#ticket-priority-select', input.priority);
  await createForm.locator('button[type="submit"]').click();

  await expect(
    page.locator('[role="status"]', { hasText: input.title }),
    `Success banner should confirm creation of "${input.title}"`
  ).toBeVisible();
}

test.describe('Ticket Form Validation, Status Updates & Dashboard Filters', () => {
  test('Validates required form fields, updates status to in_progress, and filters dashboard tickets', async ({ page }) => {
    const runId = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const employee = {
      name: `Validation Filter Emp ${runId}`,
      email: `e2e.val.filter.${runId}@synthetic.corp`,
      password: 'FilterTest!2026',
    };
    const hardwareTitle = `E2E Hardware Dock ${runId}`;
    const networkTitle = `E2E Network Outage ${runId}`;

    // Register a unique synthetic employee through the UI
    await page.goto('/');
    await page.click('#switch-to-register-button');
    await page.fill('#register-name-input', employee.name);
    await page.fill('#register-email-input', employee.email);
    await page.fill('#register-password-input', employee.password);
    await page.fill('#register-confirm-password-input', employee.password);
    await page.click('#register-submit-button');

    await expect(
      page.getByRole('heading', { name: 'Support Tickets Dashboard' }),
      'Employee registration should complete and auto-login to the dashboard'
    ).toBeVisible({ timeout: 15000 });
    await expect(page.locator('#user-display-name')).toHaveText(employee.name);
    await expect(page.locator('#user-role-badge')).toHaveText('Employee');

    // 1. Ticket form validation: submit empty required fields and whitespace title
    await page.getByRole('button', { name: '+ Create Ticket' }).click();
    const createForm = page.locator('form[aria-label="Create support ticket form"]');
    await expect(createForm).toBeVisible();
    await expect(page.locator('#ticket-user-select')).toBeVisible();

    const submitButton = createForm.locator('button[type="submit"]');
    await expect(submitButton).toBeEnabled();
    await submitButton.click();

    await expect(page.locator('#title-error'), 'Empty title should show #title-error').toHaveText(
      'Title is required and cannot be empty or whitespace only.'
    );
    await expect(page.locator('#user-error'), 'Unselected employee should show #user-error').toHaveText(
      'Please select a valid employee for this ticket.'
    );
    await expect(page.locator('#category-error'), 'Empty category should show #category-error').toHaveText(
      'Category is required and cannot be empty or whitespace only.'
    );

    // Whitespace-only title must also be blocked
    await page.fill('#ticket-title-input', '   ');
    await submitButton.click();
    await expect(page.locator('#title-error')).toHaveText(
      'Title is required and cannot be empty or whitespace only.'
    );
    await expect(createForm, 'Invalid submission must keep modal form open').toBeVisible();

    // Cancel modal before creating the two valid test tickets
    await createForm.getByRole('button', { name: 'Cancel' }).click();
    await expect(createForm).toHaveCount(0);

    // 2. Create two distinguishable tickets (Hardware/Low and Network/High)
    await createTicketViaUi(page, {
      title: hardwareTitle,
      description: 'USB-C docking station intermittently disconnects external displays.',
      category: 'Hardware',
      priority: 'low',
      requesterEmail: employee.email,
    });

    await createTicketViaUi(page, {
      title: networkTitle,
      description: 'Corporate office Wi-Fi gateway drops packets across Floor 4.',
      category: 'Network',
      priority: 'high',
      requesterEmail: employee.email,
    });

    const hardwareCard = page.locator('article.ticket-card').filter({ hasText: hardwareTitle });
    const networkCard = page.locator('article.ticket-card').filter({ hasText: networkTitle });
    await expect(hardwareCard, 'Hardware Low ticket should appear on dashboard').toBeVisible();
    await expect(hardwareCard.getByText('Hardware', { exact: true })).toBeVisible();
    await expect(hardwareCard.getByText('LOW', { exact: true })).toBeVisible();
    await expect(hardwareCard.getByText('OPEN', { exact: true })).toBeVisible();

    await expect(networkCard, 'Network High ticket should appear on dashboard').toBeVisible();
    await expect(networkCard.getByText('Network', { exact: true })).toBeVisible();
    await expect(networkCard.getByText('HIGH', { exact: true })).toBeVisible();
    await expect(networkCard.getByText('OPEN', { exact: true })).toBeVisible();

    // 3. Open Hardware ticket and update status to in_progress
    await hardwareCard.getByRole('button', { name: /View Details/i }).click();
    await expect(page.locator('#ticket-detail-title')).toHaveText(hardwareTitle);

    const statusSelect = page.locator('select[id^="status-select-"]');
    await expect(statusSelect).toHaveValue('open');
    await statusSelect.selectOption('in_progress');

    await expect(
      page.locator('[role="status"]', { hasText: 'Status successfully updated to "IN PROGRESS"' }),
      'Status banner should confirm transition to IN PROGRESS'
    ).toBeVisible();
    await expect(statusSelect).toHaveValue('in_progress');
    await expect(page.locator('article').getByText('IN PROGRESS', { exact: true })).toBeVisible();

    // Return to dashboard and reload to verify persistence
    await page.getByRole('button', { name: /Back to Tickets/i }).click();
    await expect(page.getByRole('heading', { name: 'Support Tickets Dashboard' })).toBeVisible();
    await page.reload();
    await expect(
      page.getByRole('heading', { name: 'Support Tickets Dashboard' })
    ).toBeVisible({ timeout: 15000 });

    await expect(hardwareCard).toBeVisible();
    await expect(hardwareCard.getByText('IN PROGRESS', { exact: true })).toBeVisible();
    await expect(networkCard).toBeVisible();
    await expect(networkCard.getByText('OPEN', { exact: true })).toBeVisible();

    // 4. Dashboard filters and search
    const clearFiltersBtn = page.getByRole('button', { name: 'Clear Filters', exact: true });

    // Filter by High priority -> only Network High ticket visible
    await page.selectOption('#filter-priority', 'high');
    await expect(networkCard, 'High priority filter should display Network High ticket').toBeVisible();
    await expect(hardwareCard, 'High priority filter should hide Low priority ticket').toHaveCount(0);

    await clearFiltersBtn.click();
    await expect(hardwareCard).toBeVisible();
    await expect(networkCard).toBeVisible();

    // Filter by in_progress status -> only updated Hardware ticket visible
    await page.selectOption('#filter-status', 'in_progress');
    await expect(hardwareCard, 'in_progress filter should display Hardware ticket').toBeVisible();
    await expect(networkCard, 'in_progress filter should hide open Network ticket').toHaveCount(0);

    await clearFiltersBtn.click();
    await expect(hardwareCard).toBeVisible();
    await expect(networkCard).toBeVisible();

    // Search by unique title of Network ticket
    await page.fill('#ticket-search', networkTitle);
    await expect(networkCard, 'Search should display matching Network ticket').toBeVisible();
    await expect(hardwareCard, 'Search should hide non-matching Hardware ticket').toHaveCount(0);

    // Clear filters/search and verify both tickets return and filter controls reset
    await clearFiltersBtn.click();
    await expect(page.locator('#ticket-search')).toHaveValue('');
    await expect(page.locator('#filter-status')).toHaveValue('');
    await expect(page.locator('#filter-priority')).toHaveValue('');
    await expect(hardwareCard).toBeVisible();
    await expect(networkCard).toBeVisible();
  });
});
