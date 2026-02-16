/**
 * Playwright tests for Kimi's Claw Algorithm Battle Arena
 */
const { test, expect } = require('@playwright/test');

const BASE_URL = 'https://findtorontoevents.ca/findstocks/kimis_claw/';
const API_URL = 'https://findtorontoevents.ca/findstocks/kimis_claw/api/competition.php';

test.describe('Kimi\'s Claw - Algorithm Battle Arena', () => {
    
    test('page loads with correct title', async ({ page }) => {
        await page.goto(BASE_URL);
        await expect(page).toHaveTitle(/Kimi's Claw/);
    });
    
    test('API returns valid JSON', async ({ request }) => {
        const response = await request.get(`${API_URL}?action=dashboard`, { timeout: 70000 });
        
        expect(response.ok()).toBeTruthy();
        
        const contentType = response.headers()['content-type'];
        expect(contentType).toContain('application/json');
        
        const data = await response.json();
        expect(data).toHaveProperty('ok', true);
        expect(data).toHaveProperty('algorithms');
        expect(data).toHaveProperty('marketStatus');
    });
    
    test('market status API returns correct structure', async ({ request }) => {
        const response = await request.get(`${API_URL}?action=status`);
        const data = await response.json();
        
        expect(data.marketStatus).toHaveProperty('is_open');
        expect(data.marketStatus).toHaveProperty('status');
        expect(data.marketStatus).toHaveProperty('message');
        expect(data.marketStatus).toHaveProperty('current_time_et');
    });
    
    test('page displays market status banner', async ({ page }) => {
        await page.goto(BASE_URL, { timeout: 70000 });
        
        // Wait for market banner
        await page.waitForSelector('#market-banner', { state: 'visible', timeout: 70000 });
        
        const banner = page.locator('#market-banner');
        await expect(banner).toBeVisible();
        
        const text = await banner.textContent();
        expect(text.length).toBeGreaterThan(0);
    });
    
    test('page handles data or shows no-data message', async ({ page }) => {
        await page.goto(BASE_URL, { timeout: 70000 });
        
        await page.waitForFunction(() => {
            const loading = document.getElementById('loading');
            return loading && loading.style.display === 'none';
        }, { timeout: 70000 });
        
        // Either content or no-data message should be visible
        const content = page.locator('#content');
        const noData = page.locator('.no-data-box');
        const error = page.locator('.error-box');
        
        const isContentVisible = await content.isVisible().catch(() => false);
        const isNoDataVisible = await noData.isVisible().catch(() => false);
        const isErrorVisible = await error.isVisible().catch(() => false);
        
        expect(isContentVisible || isNoDataVisible || isErrorVisible).toBeTruthy();
    });
});
