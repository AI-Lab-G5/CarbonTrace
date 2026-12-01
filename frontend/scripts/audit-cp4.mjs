import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright';

const run = promisify(execFile);
const base = process.env.CARBONTRACE_E2E_URL || 'http://127.0.0.1:3000';
const cli = process.env.CARBONTRACE_LIGHTHOUSE_CLI;
const email = process.env.CARBONTRACE_AUDIT_EMAIL;
const password = process.env.CARBONTRACE_AUDIT_PASSWORD;
const month = process.env.CARBONTRACE_AUDIT_MONTH;
if (!cli || !email || !password || !month) {
  throw new Error('Informe CARBONTRACE_LIGHTHOUSE_CLI, CARBONTRACE_AUDIT_EMAIL, CARBONTRACE_AUDIT_PASSWORD e CARBONTRACE_AUDIT_MONTH.');
}

const directory = new URL('../../docs/frontend/evidencias/cp4/lighthouse/', import.meta.url);
const profile = await mkdtemp(join(tmpdir(), 'carbontrace-cp4-audit-'));
let browser;
try {
  await mkdir(directory, { recursive: true });
  browser = await chromium.launchPersistentContext(profile, {
    headless: true,
    args: ['--remote-debugging-port=0'],
  });
  const [port] = (await readFile(join(profile, 'DevToolsActivePort'), 'utf8')).trim().split(/\r?\n/);
  const debuggerStatus = await fetch(`http://127.0.0.1:${port}/json/version`);
  if (!debuggerStatus.ok) throw new Error('O Chromium não expôs a sessão DevTools.');
  const [page] = browser.pages();
  const routes = [
    ['/', 'inicio', /^CarbonTrace$/],
    ['/entrar', 'entrar', 'Entrar no CarbonTrace'],
    ['/unidades', 'unidades', 'Unidades da empresa'],
    ['/consumos', 'consumos', 'Coleta mensal'],
    ['/dashboard', 'dashboard', 'Dashboard da rede'],
  ];

  let failed = false;
  for (const [route, name, heading] of routes) {
    if (route === '/unidades') {
      await page.goto(new URL('/entrar', base).href);
      await page.getByLabel('E-mail').fill(email);
      await page.getByLabel('Senha', { exact: true }).fill(password);
      await page.getByRole('button', { name: 'Entrar', exact: true }).click();
      await page.getByRole('heading', { name: heading, exact: true }).waitFor();
    }
    const target = new URL(route, base);
    if (route === '/dashboard') target.searchParams.set('competencia', month);
    await page.goto(target.href);
    await page.getByRole('heading', { name: heading, level: 1 }).waitFor();
    if (route === '/dashboard') await page.getByText('Total do recorte', { exact: true }).waitFor();
    if (new URL(page.url()).pathname !== route) throw new Error(`Rota inesperada antes da auditoria de ${route}`);

    let audit;
    try {
      audit = await run(process.execPath, [
        cli, target.href, '--hostname=127.0.0.1', `--port=${port}`,
        '--disable-storage-reset', '--only-categories=accessibility',
        '--output=json', '--output-path=stdout',
      ], { encoding: 'utf8', timeout: 150_000, maxBuffer: 10 * 1024 * 1024 });
    } catch (error) {
      throw new Error(`Lighthouse falhou em ${route}: ${error.stderr?.slice(-1800) || error.message}`, { cause: error });
    }
    const report = JSON.parse(audit.stdout);
    if (report.runtimeError || new URL(report.finalDisplayedUrl).pathname !== route) {
      throw new Error(`Relatório inválido para ${route}: ${report.finalDisplayedUrl}`);
    }
    const score = Math.round(100 * report.categories.accessibility.score);
    if (!Number.isFinite(score) || report.categories.accessibility.score === null) throw new Error(`Sem pontuação em ${route}`);

    // Mantém os resultados oficiais da categoria sem capturas ou outros dados de sessão.
    const category = report.categories.accessibility;
    const audits = Object.fromEntries(category.auditRefs.map(({ id }) => [id, report.audits[id]]));
    const output = JSON.stringify({
      lighthouseVersion: report.lighthouseVersion, fetchTime: report.fetchTime,
      requestedUrl: report.requestedUrl, finalDisplayedUrl: report.finalDisplayedUrl,
      userAgent: report.userAgent, configSettings: report.configSettings,
      categories: { accessibility: category }, audits,
    }, null, 2);
    if (output.includes(email) || output.includes(password) || /eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\./.test(output)) {
      throw new Error(`Dado de sessão encontrado no relatório de ${route}`);
    }
    await writeFile(new URL(`${name}.json`, directory), output + '\n');
    failed ||= score < 90;
    console.log(`${route} ${score}/100`);
  }
  if (failed) process.exitCode = 1;
} finally {
  await browser?.close();
  await rm(profile, { recursive: true, force: true });
}
