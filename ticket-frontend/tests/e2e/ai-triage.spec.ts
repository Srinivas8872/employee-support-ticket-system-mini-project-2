import { test, expect } from '@playwright/test';

interface TriageRequestPayload {
  title: string;
  description: string;
}

test.describe('AI Triage Assessment & Fallback Flow (Mocked)', () => {
  test('Validates missing inputs, renders fallback triage, and applies accepted triage suggestion', async ({ page }) => {
    const runId = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const employee = {
      name: `AI Triage Emp ${runId}`,
      email: `e2e.ai.triage.${runId}@synthetic.corp`,
      password: 'AiTriage!2026',
    };
    const ticketTitle = `VPN Gateway Error ${runId}`;
    const ticketDescription = 'Corporate VPN client fails with timeout when authenticating on laptop.';

    const capturedTriageRequests: TriageRequestPayload[] = [];
    let mockMode: 'fallback' | 'success' = 'fallback';

    const fallbackResponse = {
      category: 'General',
      priority: 'medium',
      explanation: 'AI unavailable; manual triage required.',
      suggested_reply:
        'Thank you for reaching out to IT Support. We have received your ticket and our team is reviewing it. We appreciate your patience and will follow up shortly.',
      metadata: {
        latency_ms: 12.5,
        provider: 'google-genai',
        status: 'fallback',
        retries: 0,
        prompt_tokens: null,
        completion_tokens: null,
        total_tokens: null,
      },
    };

    const successResponse = {
      category: 'Network',
      priority: 'high',
      explanation: 'VPN gateway authentication timeout blocks remote corporate connectivity.',
      suggested_reply:
        'We have escalated your VPN connectivity issue to High priority. Our Network team is inspecting gateway logs and will update you shortly.',
      metadata: {
        latency_ms: 145.2,
        provider: 'google-genai',
        status: 'success',
        retries: 0,
        prompt_tokens: 95,
        completion_tokens: 42,
        total_tokens: 137,
      },
    };

    // Mock POST /api/v1/triage so zero external Gemini calls occur
    await page.route('**/api/v1/triage', async (route) => {
      const request = route.request();
      expect(request.method()).toBe('POST');
      const body = request.postDataJSON() as TriageRequestPayload;
      capturedTriageRequests.push(body);

      const payload = mockMode === 'fallback' ? fallbackResponse : successResponse;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(payload),
      });
    });

    // Mock suggestion logging endpoint invoked by handleAcceptTriage
    await page.route('**/api/suggestions/log', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ success: true, message: 'Decision logged (mocked)' }),
      });
    });

    // 1. Register a unique synthetic employee via UI and wait for dashboard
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

    // Open Create Ticket modal containing the AI Triage trigger
    await page.getByRole('button', { name: '+ Create Ticket' }).click();
    await expect(page.locator('form[aria-label="Create support ticket form"]')).toBeVisible();

    const triageButton = page.locator('#ai-triage-button');
    await expect(triageButton).toBeVisible();

    // 2. Validate missing title and missing description without sending API requests
    await triageButton.click();
    await expect(
      page.locator('[role="alert"]', { hasText: 'Please enter a ticket title before generating AI triage.' }),
      'Missing title should trigger AI triage validation alert'
    ).toBeVisible();
    expect(capturedTriageRequests.length, 'No triage API request should fire without a title').toBe(0);

    await page.fill('#ticket-title-input', ticketTitle);
    await triageButton.click();
    await expect(
      page.locator('[role="alert"]', {
        hasText: 'Please provide a ticket description to generate accurate AI triage.',
      }),
      'Missing description should trigger AI triage validation alert'
    ).toBeVisible();
    expect(
      capturedTriageRequests.length,
      'No triage API request should fire without a description'
    ).toBe(0);

    // 3. Mock fallback response (metadata.status = "fallback")
    await page.fill('#ticket-description-input', ticketDescription);
    mockMode = 'fallback';
    await triageButton.click();

    const triagePanel = page.locator('#ai-triage-panel');
    await expect(triagePanel, 'AI triage panel should render fallback assessment').toBeVisible();
    await expect(triagePanel.getByText('Manual Fallback (AI Unavailable)')).toBeVisible();
    await expect(page.locator('#triage-category')).toHaveText(fallbackResponse.category);
    await expect(page.locator('#triage-priority')).toHaveText(fallbackResponse.priority);
    await expect(page.locator('#triage-explanation')).toHaveText(fallbackResponse.explanation);
    await expect(page.locator('#triage-suggested-reply')).toHaveText(fallbackResponse.suggested_reply);

    expect(capturedTriageRequests.length).toBe(1);
    expect(capturedTriageRequests[0]).toEqual({
      title: ticketTitle,
      description: ticketDescription,
    });

    // 4. Mock successful triage response and accept recommendation into ticket form
    mockMode = 'success';
    await triageButton.click();

    await expect(triagePanel.getByText('AI Triage Complete')).toBeVisible();
    await expect(page.locator('#triage-category')).toHaveText(successResponse.category);
    await expect(page.locator('#triage-priority')).toHaveText(successResponse.priority);
    await expect(page.locator('#triage-explanation')).toHaveText(successResponse.explanation);
    await expect(page.locator('#triage-suggested-reply')).toHaveText(successResponse.suggested_reply);

    const acceptButton = page.locator('#triage-accept-button');
    await expect(acceptButton).toBeVisible();
    await acceptButton.click();

    await expect(
      page.locator('#ticket-category-input'),
      'Accepting AI triage should populate Category input'
    ).toHaveValue('Network');
    await expect(
      page.locator('#ticket-priority-select'),
      'Accepting AI triage should populate Priority select'
    ).toHaveValue('high');
  });
});
