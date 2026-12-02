import { test, expect } from '@playwright/test';

const EMPLOYEE_CREDENTIALS = {
  username: 'alice.montgomery@synthetic.corp',
  password: 'TestEmployee123!',
};

test.describe('Frontend Authentication & Session Workflows', () => {
  test('1. Unauthenticated users see Login screen on root navigation', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('#login-email-input')).toBeVisible();
    await expect(page.locator('#login-password-input')).toBeVisible();
    await expect(page.locator('#login-submit-button')).toBeVisible();
  });

  test('2. Login with incorrect password displays error message', async ({ page }) => {
    await page.goto('/');
    await page.fill('#login-email-input', EMPLOYEE_CREDENTIALS.username);
    await page.fill('#login-password-input', 'WrongPassword999!');
    await page.click('#login-submit-button');

    const alert = page.locator('[role="alert"]');
    await expect(alert).toBeVisible();
    await expect(page.locator('#login-email-input')).toBeVisible();
  });

  test('3. Successful login loads dashboard, displays user details in header, and persists across refresh', async ({ page }) => {
    await page.goto('/');
    await page.fill('#login-email-input', EMPLOYEE_CREDENTIALS.username);
    await page.fill('#login-password-input', EMPLOYEE_CREDENTIALS.password);
    await page.click('#login-submit-button');

    // Wait for dashboard to load
    await expect(page.locator('#user-display-name')).toBeVisible();
    await expect(page.locator('#user-role-badge')).toBeVisible();
    await expect(page.locator('#user-logout-button')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Support Tickets Dashboard' })).toBeVisible();

    // Verify token exists in localStorage
    const token = await page.evaluate(() => localStorage.getItem('support_portal_token'));
    expect(token).toBeTruthy();

    // Reload page to verify session persistence
    await page.reload();
    await expect(page.locator('#user-display-name')).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Support Tickets Dashboard' })).toBeVisible();
  });

  test('4. Sign Out button clears session and returns to login screen', async ({ page }) => {
    await page.goto('/');
    await page.fill('#login-email-input', EMPLOYEE_CREDENTIALS.username);
    await page.fill('#login-password-input', EMPLOYEE_CREDENTIALS.password);
    await page.click('#login-submit-button');

    await expect(page.locator('#user-logout-button')).toBeVisible();
    await page.click('#user-logout-button');

    // Verify redirected back to login
    await expect(page.locator('#login-email-input')).toBeVisible();
    const token = await page.evaluate(() => localStorage.getItem('support_portal_token'));
    expect(token).toBeNull();
  });

  test('5. Employee registration creates account and logs in to dashboard', async ({ page }) => {
    const uniqueEmail = `test.emp.${Date.now()}@synthetic.corp`;
    await page.goto('/');
    await page.click('#switch-to-register-button');

    await expect(page.locator('#register-name-input')).toBeVisible();
    await page.fill('#register-name-input', 'Test New Employee');
    await page.fill('#register-email-input', uniqueEmail);
    await page.fill('#register-password-input', 'SecurePass123!');
    await page.fill('#register-confirm-password-input', 'SecurePass123!');
    await page.click('#register-submit-button');

    // Wait for auto-login and navigation to dashboard
    await expect(page.locator('#user-display-name')).toBeVisible();
    await expect(page.locator('#user-display-name')).toHaveText('Test New Employee');
    await expect(page.locator('#user-role-badge')).toHaveText('Employee');
  });
});
