import { defineConfig } from '@playwright/test';
export default defineConfig({ testDir: './e2e', testMatch: 'real.spec.ts', timeout: 180000, expect: { timeout: 45000 }, workers: 1, use: { baseURL: process.env.CARBONTRACE_E2E_URL || 'http://127.0.0.1:3000', screenshot: 'only-on-failure' }, reporter: 'list' });
