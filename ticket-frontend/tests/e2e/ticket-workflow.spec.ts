import { test, expect } from '@playwright/test';

test.describe('Employee End-to-End Ticket Lifecycle Workflow', () => {
  test('Register, log in via UI, create ticket, update priority, close ticket, and verify closed status', async ({ page }) => {
    const uniqueRunId = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const employeeName = `E2E Employee ${uniqueRunId}`;
    const employeeEmail = `e2e.employee.${uniqueRunId}@synthetic.corp`;
    const employeePassword = 'E2eWorkflow!2026';

    const ticketTitle = `E2E VPN Timeout ${uniqueRunId}`;
    const ticketDescription = `Automated E2E test verifying ticket creation, update, and closure (${uniqueRunId}).`;
    const ticketCategory = 'Network';

    // 1. Navigate to application root and register a fresh synthetic employee via UI
    await page.goto('/');
    await expect(page.locator('#login-email-input'), 'Root page should display login email input').toBeVisible();

    await page.click('#switch-to-register-button');
    await expect(page.locator('#register-name-input'), 'Registration form should be visible').toBeVisible();

    await page.fill('#register-name-input', employeeName);
    await page.fill('#register-email-input', employeeEmail);
    await page.fill('#register-password-input', employeePassword);
    await page.fill('#register-confirm-password-input', employeePassword);
    await page.click('#register-submit-button');

    // Wait for registration auto-login to load the dashboard
    await expect(page.locator('#user-display-name'), 'Registered employee name should appear in header').toHaveText(employeeName);
    await expect(page.locator('#user-role-badge'), 'Registered user role badge should show Employee').toHaveText('Employee');
    await expect(page.locator('#user-logout-button'), 'Logout button should be visible').toBeVisible();

    // 2. Sign out and explicitly authenticate through the Login UI (no localStorage or header injection)
    await page.click('#user-logout-button');
    await expect(page.locator('#login-email-input'), 'Signing out should return to the login form').toBeVisible();

    await page.fill('#login-email-input', employeeEmail);
    await page.fill('#login-password-input', employeePassword);
    await page.click('#login-submit-button');

    // 3. Verify navigation to the ticket dashboard
    await expect(
      page.getByRole('heading', { name: 'Support Tickets Dashboard' }),
      'Dashboard heading should be visible after UI login'
    ).toBeVisible();
    await expect(page.locator('#user-display-name')).toHaveText(employeeName);
    await expect(page.locator('#user-role-badge')).toHaveText('Employee');

    // 4. Create a ticket with unique title, description, category, and priority
    await page.getByRole('button', { name: '+ Create Ticket' }).click();
    const createForm = page.locator('form[aria-label="Create support ticket form"]');
    await expect(createForm, 'Create ticket modal form should open').toBeVisible();

    await page.fill('#ticket-title-input', ticketTitle);
    await page.fill('#ticket-description-input', ticketDescription);

    // Select the newly registered employee in the requester dropdown
    const userSelect = page.locator('#ticket-user-select');
    await expect(userSelect, 'Requester dropdown should load registered users').toBeVisible();
    const userOption = userSelect.locator('option', { hasText: employeeEmail });
    await expect(userOption, 'Requester dropdown should contain newly registered employee').toHaveCount(1);
    const userOptionValue = await userOption.getAttribute('value');
    expect(userOptionValue, 'Requester option value should be a valid user ID').toBeTruthy();
    await userSelect.selectOption(userOptionValue!);

    await page.fill('#ticket-category-input', ticketCategory);
    await page.selectOption('#ticket-priority-select', 'medium');

    await createForm.locator('button[type="submit"]').click();

    // 5. Verify ticket creation confirmation and dashboard card rendering
    await expect(
      page.locator('[role="status"]', { hasText: ticketTitle }),
      'Success banner should confirm the newly created ticket'
    ).toBeVisible();

    const ticketCard = page.locator('article.ticket-card').filter({ hasText: ticketTitle });
    await expect(ticketCard, 'Newly created ticket card should appear on the dashboard').toBeVisible();
    await expect(ticketCard.getByText(ticketCategory, { exact: true })).toBeVisible();
    await expect(ticketCard.getByText('MEDIUM', { exact: true })).toBeVisible();
    await expect(ticketCard.getByText('OPEN', { exact: true })).toBeVisible();
    await expect(ticketCard.getByText('WITHIN SLA', { exact: true })).toBeVisible();

    // 6. Open the newly created ticket detail view
    await ticketCard.getByRole('button', { name: /View Details/i }).click();
    await expect(
      page.locator('#ticket-detail-title'),
      'Ticket detail page should display the created ticket title'
    ).toHaveText(ticketTitle);
    await expect(page.locator('article').getByText(ticketDescription)).toBeVisible();

    // 7. Update ticket priority from medium to high
    const prioritySelect = page.locator('select[id^="priority-select-"]');
    await expect(prioritySelect, 'Priority selector should be visible on ticket detail page').toHaveValue('medium');
    await prioritySelect.selectOption('high');

    // 8. Verify updated priority value and badge are displayed
    await expect(
      page.locator('[role="status"]', { hasText: 'Priority updated to "HIGH"' }),
      'Status banner should confirm priority update'
    ).toBeVisible();
    await expect(prioritySelect).toHaveValue('high');
    await expect(
      page.locator('article').getByText('HIGH', { exact: true }),
      'Updated HIGH priority badge should be displayed'
    ).toBeVisible();

    // 9. Change ticket status to closed
    const statusSelect = page.locator('select[id^="status-select-"]');
    await expect(statusSelect, 'Initial ticket status should be open').toHaveValue('open');
    await statusSelect.selectOption('closed');

    // 10. Verify closed status on detail page and persisted on dashboard after reload
    await expect(
      page.locator('[role="status"]', { hasText: 'Status successfully updated to "CLOSED"' }),
      'Status banner should confirm ticket closure'
    ).toBeVisible();
    await expect(statusSelect, 'Status selector should show closed').toHaveValue('closed');
    await expect(
      page.locator('article').getByText('CLOSED', { exact: true }),
      'CLOSED status badge should be visible on ticket detail view'
    ).toBeVisible();
    await expect(
      page.locator('article').getByText('SLA MET', { exact: true }),
      'Closed ticket should display SLA MET badge'
    ).toBeVisible();

    // Return to dashboard and reload to verify closed state persists in database
    await page.getByRole('button', { name: /Back to Tickets/i }).click();
    await expect(page.getByRole('heading', { name: 'Support Tickets Dashboard' })).toBeVisible();
    await page.reload();

    const persistedCard = page.locator('article.ticket-card').filter({ hasText: ticketTitle });
    await expect(persistedCard, 'Closed ticket card should remain visible after reload').toBeVisible();
    await expect(persistedCard.getByText('HIGH', { exact: true })).toBeVisible();
    await expect(persistedCard.getByText('CLOSED', { exact: true })).toBeVisible();
    await expect(persistedCard.getByText('SLA MET', { exact: true })).toBeVisible();
  });
});
