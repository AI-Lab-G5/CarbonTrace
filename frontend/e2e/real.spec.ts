import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
const suffix = randomUUID();
const password = randomUUID();
const emailA = `front-a-${suffix}@example.test`;
const emailB = `front-b-${suffix}@example.test`;
const authUrl = process.env.CARBONTRACE_E2E_AUTH_URL || 'http://127.0.0.1:9099';
const signInUrl = `${authUrl}/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo-carbontrace-key`;
const backendRoot = process.env.CARBONTRACE_E2E_BACKEND_ROOT || '..';
const composeFiles = (process.env.CARBONTRACE_E2E_COMPOSE_FILES || 'docker-compose.yml;compose.frontend-test.yml').split(';');
const nativePython = process.env.CARBONTRACE_E2E_NATIVE_PYTHON;
const compose = ['compose', '-p', process.env.CARBONTRACE_E2E_PROJECT || 'carbontrace-front-test', ...composeFiles.flatMap(file => ['-f', file])];

function runFixture(code: string) {
 const input = `import os\nassert os.environ.get("AUTH_MODE") == "emulator"\nassert os.environ.get("FIREBASE_PROJECT_ID") == "demo-carbontrace"\nassert os.environ.get("FIREBASE_AUTH_EMULATOR_HOST")\nassert os.environ.get("FIRESTORE_EMULATOR_HOST")\n${code}`;
 return nativePython
  ? spawnSync(nativePython, ['-'], { cwd: `${backendRoot}/backend`, input, encoding: 'utf8', timeout: 60_000 })
  : spawnSync('docker', [...compose, 'exec', '-T', 'backend', 'python', '-'], { cwd: backendRoot, input, encoding: 'utf8', timeout: 60_000 });
}

test.beforeAll(() => {
 const code = `import firebase_admin\nfrom firebase_admin import auth\nfirebase_admin.initialize_app(options={"projectId":"demo-carbontrace"})\nfor email,tenant in ${JSON.stringify([[emailA,'empresa-a'],[emailB,'empresa-b']])}:\n u=auth.create_user(email=email,password=${JSON.stringify(password)})\n auth.set_custom_user_claims(u.uid,{"tenant_id":tenant,"papel":"funcionario"})\n`;
 const result = runFixture(code);
 if(result.status !== 0) throw new Error(`Provisionamento falhou: ${result.error?.message || result.stderr}`);
});
test('J1-J3 real: cadastro, consumo, recarga, fator original e logout', async ({page,request}, testInfo) => {
 await page.goto('/');
 await page.getByRole('navigation',{name:'Navegação principal'}).getByRole('link',{name:'Entrar',exact:true}).click();
 await page.getByLabel('E-mail').fill(emailA); await page.getByLabel('Senha', {exact:true}).fill(password);
 await page.getByRole('button',{name:'Entrar',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Unidades da empresa'})).toBeVisible();
 await page.getByLabel('Nome',{exact:true}).fill(`Loja ${suffix}`);
 await page.getByLabel('Código da unidade').fill(`loja-${suffix}`);
 await page.getByLabel('Cidade',{exact:true}).fill('Brasilia'); await page.getByLabel('UF',{exact:true}).fill('DF');
 await page.getByRole('option', { name: /Distrito Federal/ }).click();
 await page.getByRole('checkbox', {name:'Eletricidade'}).check();
 await page.getByRole('button',{name:'Cadastrar',exact:true}).click();
 await expect(page.getByText('✓ Unidade cadastrada.')).toBeVisible();
 await page.getByRole('listitem').filter({hasText:`Loja ${suffix}`}).getByRole('button',{name:'Registrar consumo →'}).click();
 await page.getByLabel('Loja',{exact:true}).selectOption({label:`Loja ${suffix}`}, {timeout:10000});
 await page.getByLabel('Competência',{exact:true}).fill('2025-10');
 await page.getByLabel('Fonte',{exact:true}).selectOption('eletricidade');
 await page.getByLabel('Quantidade',{exact:true}).fill('-1');
 await page.getByLabel('Medida',{exact:true}).selectOption('MWh');
 await page.getByRole('button',{name:'Salvar consumo'}).click();
 await expect(page.getByRole('alert')).toContainText('decimal não negativa');
 await page.getByLabel('Quantidade',{exact:true}).fill('1');
 const responsePromise=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/v1/consumos') && r.request().method()==='POST');
 await page.getByRole('button',{name:'Salvar consumo'}).click();
 const response = await responsePromise;
 expect(response.request().headers()['idempotency-key']).toMatch(/^[a-f0-9-]{36}$/);
 const saved = await response.json();
 expect(saved.criado_por_uid).toBeTruthy();
 expect(saved.criado_em).toBeTruthy();
 const authA = await request.post(signInUrl,{data:{email:emailA,password,returnSecureToken:true}});
 const tokenA=(await authA.json()).idToken;
 const invalid=await request.post('/api/v1/consumos',{headers:{Authorization:`Bearer ${tokenA}`},data:{unidade_id:saved.unidade_id,competencia:'2025-10',fonte_id:'eletricidade',quantidade:'-1',unidade_medida:'MWh'}});
 expect(invalid.status()).toBe(422);
 const preserved=await request.get(`/api/v1/consumos/${saved.id}`,{headers:{Authorization:`Bearer ${tokenA}`}});
 expect((await preserved.json()).emissao_kg_co2e).toBe('38.500');
 await expect(page.getByRole('region',{name:'Resultado salvo'})).toContainText('38,500 kgCO₂e');
 await page.reload();
 await page.getByLabel('Loja',{exact:true}).selectOption({label:`Loja ${suffix}`}, {timeout:10000});
 await page.getByRole('button',{name:/Eletricidade.*outubro de 2025/i}).click();
 await page.getByText('Rastreabilidade do cálculo', {exact:false}).click();
 await expect(page.getByRole('region',{name:'Resultado salvo'})).toContainText('v1');
 await expect(page.getByText(saved.criado_por_uid, {exact:true}).first()).toBeVisible();
 await expect(page.locator('time').filter({hasText:'horário de Brasília'}).first()).toHaveAttribute('datetime',saved.criado_em);
 await page.getByRole('button',{name:'Conferir cálculo original'}).click();
 await expect(page.getByText(/Reprodução concluída/)).toBeVisible();
 await expect(page.getByText('Revisão 1 · Criação')).toBeVisible();
 await page.getByRole('button', { name: 'Corrigir consumo', exact: true }).click();
 await page.getByLabel('Quantidade corrigida').fill('2');
 await page.getByLabel('Motivo').fill('Valor conferido na conta');
 await page.getByRole('button', { name: 'Salvar correção' }).click();
 await expect(page.getByText('Revisão 2 · Correção')).toBeVisible();
 await expect(page.getByRole('region', { name: 'Resultado salvo' })).toContainText('77,000 kgCO₂e');
 await page.getByRole('button', { name: 'Cancelar lançamento', exact: true }).click();
 await page.getByLabel('Motivo').fill('Lançamento de teste');
 await page.getByRole('button', { name: 'Confirmar cancelamento' }).click();
 await expect(page.getByText('Revisão 3 · Cancelamento')).toBeVisible();
 await page.goto('/unidades');
 const store = page.getByRole('listitem').filter({ hasText: `Loja ${suffix}` });
 await store.getByRole('button', { name: 'Desativar unidade' }).click();
 await page.getByRole('button', { name: 'Confirmar desativação' }).click();
 await expect(store.getByText('Unidade desativada')).toBeVisible();
 await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
 await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBe(0);
 await page.screenshot({path:testInfo.outputPath('jornada-desktop.png'),fullPage:true});
 await page.setViewportSize({width:390,height:844});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
 await page.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
 await expect.poll(()=>page.evaluate(()=>window.scrollY)).toBe(0);
 await page.screenshot({path:testInfo.outputPath('jornada-mobile.png'),fullPage:true});
 await page.getByRole('button',{name:'Sair',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Entrar no CarbonTrace'})).toBeVisible();
 await page.getByLabel('E-mail').fill(emailB); await page.getByLabel('Senha', {exact:true}).fill(password); await page.getByRole('button',{name:'Entrar',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Unidades da empresa'})).toBeVisible();
 await expect(page.getByText(`Loja ${suffix}`,{exact:true})).toHaveCount(0);
 const login=await request.post(signInUrl,{data:{email:emailB,password,returnSecureToken:true}});
 const {idToken}=await login.json();
 const denied=await request.get(`/api/v1/consumos/${saved.id}`,{headers:{Authorization:`Bearer ${idToken}`}});
 expect(denied.status()).toBe(404);
});

const j4Email = `front-j4-${suffix}@example.test`;

test('J4 e J5 reais: snapshots, filtros, exportações e isolamento', async ({ page, request }, testInfo) => {
 const tenant = `front-j4-${suffix}`;
 const fixture = `
import firebase_admin
from firebase_admin import auth
from app.db import get_db

firebase_admin.initialize_app(options={"projectId": "demo-carbontrace"})
user = auth.create_user(email=${JSON.stringify(j4Email)}, password=${JSON.stringify(password)})
auth.set_custom_user_claims(user.uid, {"tenant_id": ${JSON.stringify(tenant)}, "papel": "funcionario"})
root = get_db().collection("tenants").document(${JSON.stringify(tenant)})
root.collection("unidades").document("pendente").set({
    "nome": "Loja pendente", "codigo": "pendente", "cidade": "Cidade QA", "uf": "SP",
    "fontes_esperadas": ["eletricidade"],
})
for index, region in enumerate(["DF", "DF", "SP"], start=1):
    unit_id = f"u{index}"
    root.collection("unidades").document(unit_id).set({
        "nome": f"Loja QA {index}", "codigo": unit_id, "cidade": "Cidade QA", "uf": region,
        "fontes_esperadas": ["eletricidade"],
    })
    for month, amounts in [("2026-01", ["100", "100", "200"]), ("2026-02", ["50", "100", "150"])]:
        amount = amounts[index - 1]
        root.collection("consumos").document(f"{month}-{unit_id}").set({
            "unidade_id": unit_id, "competencia": month, "fonte_id": "eletricidade", "escopo": "2",
            "emissao_kg_co2e": amount, "quantidade_informada": amount, "unidade_informada": "kWh",
            "quantidade_convertida": amount, "unidade_base": "kWh", "fator_versao": "qa",
            "fator_valor": "1",
        })
`;
 const seeded = runFixture(fixture);
 if (seeded.status !== 0) throw new Error(`Falha ao preparar cenário J4: ${seeded.error?.message || seeded.stderr}`);

 await page.goto('/dashboard');
 await page.getByLabel('E-mail').fill(j4Email);
 await page.getByLabel('Senha', {exact:true}).fill(password);
 await page.getByRole('button', { name: 'Entrar', exact: true }).click();
 await page.getByLabel('Competência').fill('2026-01');
 await expect(page.getByText(/Nenhum snapshot gerado/)).toBeVisible();
 await page.getByRole('button', { name: 'Gerar/Atualizar snapshot' }).click();
 const total = page.getByText('Total do recorte', { exact: true }).locator('..');
 await expect(total).toContainText('400,000 kgCO₂e');
 await expect(page.getByText('Mediana', { exact: true }).locator('..')).toContainText('100,000 kgCO₂e');
 for (const region of ['Centro-Oeste', 'Sudeste']) {
  await expect(page.getByText(region, { exact: true }).and(page.locator('dt')).locator('..')).toContainText('200,000 kgCO₂e');
 }
 const rows = page.getByRole('listitem').filter({ hasText: /Loja QA/ });
 await expect(rows).toHaveCount(3);
 await expect(rows.first()).toContainText('Loja QA 3');
 await expect(rows.first()).toContainText(/Atenção.*100,0+%/);
 await expect(page.getByText(/Fontes faltantes: Eletricidade/)).toBeVisible();
 await page.getByRole('button', {name:'Filtrar unidade Loja pendente'}).click();
 await expect(page.getByText('Coleta ausente', {exact:true})).toBeVisible();
 await expect(rows).toHaveCount(0);
 await page.getByRole('button', {name:'Limpar filtro de unidade'}).click();
 await expect(rows).toHaveCount(3);
 for (const [index, value] of [[1, '100'], [2, '100'], [3, '200']] as const) {
  await expect(rows.filter({ hasText: `Loja QA ${index}` })).toContainText(`${value},000 kgCO₂e`);
 }
 await page.getByLabel('Região').selectOption('Sudeste');
 await expect(rows).toHaveCount(1);
 await expect(rows.first()).toContainText('Loja QA 3');
 await expect(total).toContainText('400,000 kgCO₂e');
 await page.getByLabel('Unidades por página').selectOption('100');
 await expect(rows).toHaveCount(1);
 await page.reload();
 await expect(page.getByLabel('Região')).toHaveValue('Sudeste');
 await expect(total).toContainText('400,000 kgCO₂e');
 for (const format of ['CSV', 'PDF']) {
  const downloaded = page.waitForEvent('download');
  await page.getByRole('button', { name: `Exportar ${format}` }).click();
  const file = await downloaded;
  expect(file.suggestedFilename()).toBe(`carbontrace-2026-01_v001.${format.toLowerCase()}`);
  const bytes = await readFile((await file.path())!);
  await file.saveAs(testInfo.outputPath(`exemplo-snapshot.${format.toLowerCase()}`));
  expect(format === 'PDF' ? bytes.subarray(0, 5).toString() : bytes.toString()).toContain(format === 'PDF' ? '%PDF-' : '2026-01_v001');
 }
 await page.screenshot({ path: testInfo.outputPath('j4-desktop.png'), fullPage: true });
 await page.setViewportSize({ width: 390, height: 844 });
 expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
 await page.screenshot({ path: testInfo.outputPath('j4-celular.png'), fullPage: true });

 await page.getByLabel('Competência').fill('2026-02');
 await expect(page.getByText(/Nenhum snapshot gerado/)).toBeVisible();
 await page.getByRole('button', { name: 'Gerar/Atualizar snapshot' }).click();
 await expect(total).toContainText('300,000 kgCO₂e');
 await expect(rows.filter({ hasText: 'Loja QA 1' })).toContainText(/Sem alerta.*-50,0+%/);
 await expect(rows.filter({ hasText: 'Loja QA 3' })).toContainText(/Sem alerta.*50,0+%/);

 const login = await request.post(signInUrl, {
  data: { email: emailB, password, returnSecureToken: true },
 });
 const { idToken } = await login.json();
 const denied = await request.get('/api/v1/snapshots/2026-01_v001', { headers: { Authorization: `Bearer ${idToken}` } });
 expect(denied.status()).toBe(404);
});

test('API indisponível oferece recuperação real', async ({page,request}) => {
 test.skip(Boolean(nativePython), 'A parada controlada do serviço usa o Compose.');
 const stop=spawnSync('docker',[...compose,'stop','backend'],{cwd:backendRoot,encoding:'utf8',timeout:60000});
 expect(stop.status).toBe(0);
 try {
  await page.goto('/entrar');
  await expect(page.getByText('⚠ Indisponível',{exact:true})).toBeVisible({timeout:15000});
  await expect(page.getByRole('button',{name:'Tentar novamente',exact:true})).toBeVisible();
 } finally {
  const start=spawnSync('docker',[...compose,'up','-d','--no-deps','--no-build','backend'],{cwd:backendRoot,encoding:'utf8',timeout:60000});
  expect(start.status, start.error?.message || start.stderr).toBe(0);
 }
 await expect.poll(async()=> (await request.get('/api/readyz')).status(),{timeout:60000}).toBe(200);
 await page.getByRole('button',{name:'Tentar novamente',exact:true}).click();
 await expect(page.getByText('Pronta',{exact:true})).toBeVisible();
});
