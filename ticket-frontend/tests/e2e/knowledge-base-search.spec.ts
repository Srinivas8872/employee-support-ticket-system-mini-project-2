import { test, expect } from '@playwright/test';

interface KbSearchRequestPayload {
  query: string;
  top_k: number;
}

test.describe('Knowledge Base Semantic Search Interface (Mocked)', () => {
  test('Validates empty queries, sends authenticated requests, renders loading/results/empty/error states, and handles 401', async ({ page }) => {
    const runId = `${Date.now()}-${Math.floor(Math.random() * 10000)}`;
    const employee = {
      name: `KB Tester ${runId}`,
      email: `e2e.kb.search.${runId}@synthetic.corp`,
      password: 'KbSearch!2026',
    };

    const capturedRequests: Array<{ body: KbSearchRequestPayload; authHeader: string | undefined }> = [];
    let routeMode: 'success' | 'empty' | 'error_503' | 'error_401' = 'success';
    let responseDelayMs = 0;

    await page.route('**/api/v1/knowledge-base/search', async (route) => {
      const request = route.request();
      expect(request.method()).toBe('POST');

      const headers = await request.allHeaders();
      const body = request.postDataJSON() as KbSearchRequestPayload;
      capturedRequests.push({
        body,
        authHeader: headers['authorization'],
      });

      if (responseDelayMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, responseDelayMs));
      }

      if (routeMode === 'error_503') {
        await route.fulfill({
          status: 503,
          contentType: 'application/problem+json',
          body: JSON.stringify({
            type: 'about:blank',
            title: 'Service Unavailable',
            status: 503,
            detail: 'AI search embedding service is temporarily unavailable.',
          }),
        });
        return;
      }

      if (routeMode === 'error_401') {
        await route.fulfill({
          status: 401,
          contentType: 'application/problem+json',
          body: JSON.stringify({
            type: 'about:blank',
            title: 'Unauthorized',
            status: 401,
            detail: 'Could not validate credentials',
          }),
        });
        return;
      }

      if (routeMode === 'empty') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            query: body.query,
            top_k: body.top_k,
            total_results: 0,
            results: [],
          }),
        });
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          query: body.query,
          top_k: body.top_k,
          total_results: 2,
          results: [
            {
              ticket_id: 101,
              title: 'VPN Connection Fails on macOS Sequoia',
              category: 'Network',
              priority: 'high',
              similarity_score: 0.9075,
            },
            {
              ticket_id: 202,
              title: 'Office Wi-Fi Certificate Renewal Guide',
              category: 'Network',
              priority: 'medium',
              similarity_score: 0.85,
            },
          ],
        }),
      });
    });

    // 1. Register and authenticate via UI
    await page.goto('/');
    await page.click('#switch-to-register-button');
    await page.fill('#register-name-input', employee.name);
    await page.fill('#register-email-input', employee.email);
    await page.fill('#register-password-input', employee.password);
    await page.fill('#register-confirm-password-input', employee.password);
    await page.click('#register-submit-button');

    await expect(
      page.getByRole('heading', { name: 'Support Tickets Dashboard' })
    ).toBeVisible({ timeout: 15000 });

    const storedToken = await page.evaluate(() => localStorage.getItem('support_portal_token'));
    expect(storedToken).toBeTruthy();

    // 2. Navigate to Knowledge Base Search page
    await page.click('#nav-kb-search-button');
    await expect(page.getByRole('heading', { name: 'AI Knowledge Base Search' })).toBeVisible();
    await expect(page.locator('#kb-initial-state')).toBeVisible();

    const searchInput = page.locator('#kb-search-input');
    const searchSubmit = page.locator('#kb-search-submit');

    // 3. Empty and whitespace-only queries must be blocked without hitting API
    await searchSubmit.click();
    await expect(page.locator('#kb-query-error')).toContainText(
      'Please enter a support issue description before searching.'
    );
    expect(capturedRequests.length).toBe(0);

    await searchInput.fill('   ');
    await searchSubmit.click();
    await expect(page.locator('#kb-query-error')).toBeVisible();
    expect(capturedRequests.length).toBe(0);

    // 4. Typing clears validation error; pressing Enter triggers search with loading indicator
    responseDelayMs = 350;
    await searchInput.fill('Laptop cannot connect to office Wi-Fi');
    await expect(page.locator('#kb-query-error')).toHaveCount(0);

    await searchInput.press('Enter');
    await expect(page.locator('#kb-loading-state')).toBeVisible();

    // 5. Verify results, JWT Bearer auth header, default top_k=3, and percentage formatting
    await expect(page.locator('#kb-results-summary')).toHaveText('Showing 2 results');
    await expect(page.locator('#kb-loading-state')).toHaveCount(0);

    expect(capturedRequests.length).toBe(1);
    expect(capturedRequests[0].body).toEqual({
      query: 'Laptop cannot connect to office Wi-Fi',
      top_k: 3,
    });
    expect(capturedRequests[0].authHeader).toBe(`Bearer ${storedToken}`);

    const cards = page.locator('#kb-results-list li article');
    await expect(cards).toHaveCount(2);

    await expect(cards.nth(0)).toContainText('#101');
    await expect(cards.nth(0)).toContainText('VPN Connection Fails on macOS Sequoia');
    await expect(cards.nth(0)).toContainText('Network');
    await expect(cards.nth(0)).toContainText('HIGH');
    await expect(cards.nth(0)).toContainText('90.8%');

    await expect(cards.nth(1)).toContainText('#202');
    await expect(cards.nth(1)).toContainText('Office Wi-Fi Certificate Renewal Guide');
    await expect(cards.nth(1)).toContainText('MEDIUM');
    await expect(cards.nth(1)).toContainText('85%');

    // 6. Empty results state
    responseDelayMs = 0;
    routeMode = 'empty';
    await searchInput.fill('Unrecognized hardware issue');
    await searchSubmit.click();
    await expect(page.locator('#kb-empty-state')).toBeVisible();
    await expect(page.locator('#kb-empty-state')).toContainText('0 results found');
    await expect(page.locator('#kb-empty-state')).toContainText('No matching resolved tickets found');

    // 7. 503 API error displays friendly alert
    routeMode = 'error_503';
    await searchSubmit.click();
    await expect(page.getByRole('alert')).toContainText(
      'AI search embedding service is temporarily unavailable.'
    );

    // 8. 401 Unauthorized clears JWT token and returns user to login screen
    routeMode = 'error_401';
    await searchSubmit.click();
    await expect(page.locator('#login-email-input')).toBeVisible({ timeout: 10000 });
    const clearedToken = await page.evaluate(() => localStorage.getItem('support_portal_token'));
    expect(clearedToken).toBeNull();
  });
});
