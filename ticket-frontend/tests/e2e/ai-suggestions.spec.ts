import { test, expect, type Page, type APIRequestContext } from '@playwright/test';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const EMPLOYEE_CREDENTIALS = {
  username: 'alice.montgomery@synthetic.corp',
  password: 'TestEmployee123!',
};

let employeeToken: string;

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

test.describe('Gemini AI Suggestions in Ticket Creation Workflow', () => {
  test.beforeAll(async ({ playwright }) => {
    const apiContext = await playwright.request.newContext();
    employeeToken = await getAuthToken(apiContext, EMPLOYEE_CREDENTIALS);
    await apiContext.dispose();
  });

  test('Validates required fields before calling AI service', async ({ page }) => {
    await attachAuthAndNavigate(page, employeeToken);

    // Open Create Ticket modal
    await page.click('button:has-text("Create Ticket"), button:has-text("New Ticket")');

    // Click AI Suggest without filling title
    await page.click('#ai-suggest-button');
    await expect(page.locator('text=Please enter a ticket title before requesting AI suggestions.')).toBeVisible();

    // Fill title but leave description empty
    await page.fill('#ticket-title-input', 'VPN Connection Drops');
    await page.click('#ai-suggest-button');
    await expect(page.locator('text=Please provide a ticket description to get an accurate suggestion.')).toBeVisible();
  });

  test('Generates real Gemini suggestion, accepts it, and creates ticket', async ({ page }) => {
    test.setTimeout(60000); // Allow Gemini streaming response time
    await attachAuthAndNavigate(page, employeeToken);

    // Open Create Ticket modal
    await page.click('button:has-text("Create Ticket"), button:has-text("New Ticket")');

    // Fill title and description for network VPN issue
    await page.fill('#ticket-title-input', 'GlobalProtect VPN Gateway Unreachable');
    await page.fill('#ticket-description-input', 'Cannot reach internal LDAP and Jira due to gateway connection failure across our team.');

    // Click AI Suggest button
    await page.click('#ai-suggest-button');

    // Wait for streamed suggestion panel and text
    const panel = page.locator('#ai-suggestion-panel');
    await expect(panel).toBeVisible({ timeout: 20000 });

    const streamedText = page.locator('#ai-streamed-text');
    await expect(streamedText).toBeVisible();

    // Wait for generation to complete (Analysis Complete badge)
    await expect(panel.locator('text=Analysis Complete')).toBeVisible({ timeout: 30000 });

    // Assert suggested category and priority are extracted
    await expect(page.locator('#ai-suggested-category')).toHaveText('Network');
    await expect(page.locator('#ai-suggested-priority')).toHaveText('High', { ignoreCase: true });

    // Verify Accept and Override buttons are visible
    const acceptBtn = page.locator('#ai-accept-button');
    const overrideBtn = page.locator('#ai-override-button');
    await expect(acceptBtn).toBeVisible();
    await expect(overrideBtn).toBeVisible();

    // Click Accept Suggestion
    await acceptBtn.click();

    // Verify form fields were populated
    await expect(page.locator('#ticket-category-input')).toHaveValue('Network');
    await expect(page.locator('#ticket-priority-select')).toHaveValue('high');

    // Verify logging feedback confirms decision was recorded
    await expect(page.locator('#ai-logging-feedback')).toBeVisible();
    await expect(page.locator('#ai-logging-feedback')).toContainText('decision logged');

    // Select employee Alice Montgomery (id=1)
    await page.selectOption('#ticket-user-select', '1');

    // Submit ticket creation form
    await page.click('button[type="submit"]:has-text("Create Ticket")');

    // Verify ticket appears on dashboard
    const ticketCard = page.locator('article.ticket-card, div.ticket-card').filter({
      hasText: 'GlobalProtect VPN Gateway Unreachable',
    });
    await expect(ticketCard).toBeVisible({ timeout: 10000 });
    await expect(ticketCard.locator('text=Network')).toBeVisible();
    await expect(ticketCard.locator('text=WITHIN SLA')).toBeVisible();
  });

  test('Generates real Gemini suggestion, overrides it, and verifies log', async ({ page }) => {
    test.setTimeout(60000);
    await attachAuthAndNavigate(page, employeeToken);

    // Open Create Ticket modal
    await page.click('button:has-text("Create Ticket"), button:has-text("New Ticket")');

    // Fill title and description for hardware issue
    await page.fill('#ticket-title-input', 'Monitor Flickering in Conference Room B');
    await page.fill('#ticket-description-input', 'Display flashes intermittently when HDMI cable is slightly moved. Replacement cable might be needed.');

    // Manually specify custom values first
    await page.fill('#ticket-category-input', 'Facilities');
    await page.selectOption('#ticket-priority-select', 'low');

    // Click AI Suggest button
    await page.click('#ai-suggest-button');

    // Wait for analysis to complete
    const panel = page.locator('#ai-suggestion-panel');
    await expect(panel.locator('text=Analysis Complete')).toBeVisible({ timeout: 30000 });

    // Click Override button
    const overrideBtn = page.locator('#ai-override-button');
    await overrideBtn.click();

    // Verify manual values were retained
    await expect(page.locator('#ticket-category-input')).toHaveValue('Facilities');
    await expect(page.locator('#ticket-priority-select')).toHaveValue('low');

    // Verify override logging feedback
    await expect(page.locator('#ai-logging-feedback')).toBeVisible();
    await expect(page.locator('#ai-logging-feedback')).toContainText('override decision logged');

    // Verify log file exists and contains both accepted and overridden entries
    const logFilePath = path.resolve(__dirname, '../../../ai-service/data/suggestions.jsonl');
    expect(fs.existsSync(logFilePath)).toBe(true);

    const logContent = fs.readFileSync(logFilePath, 'utf-8');
    expect(logContent).toContain('"action":"accepted"');
    expect(logContent).toContain('"action":"overridden"');
  });
});
