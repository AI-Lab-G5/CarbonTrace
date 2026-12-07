import http from 'k6/http';
import { check, fail, sleep } from 'k6';
import { Trend } from 'k6/metrics';

// O arquivo contem somente tokens efemeros de emulador e fica fora do Git.
const fixture = JSON.parse(open(__ENV.K6_FIXTURE || '../../qa-results/k6-input.json'));
const base = (__ENV.K6_API_URL || 'http://127.0.0.1:18000').replace(/\/$/, '');
if (!/^http:\/\/(127\.0\.0\.1|localhost|backend)(:\d+)?$/.test(base)) {
  throw new Error('Carga permitida apenas na API local do Compose.');
}
if (fixture.project_id !== 'demo-carbontrace' || !fixture.tenant_id.startsWith('qa-k6-')) {
  throw new Error('Fixture exclusiva do emulador obrigatoria.');
}
const reads = new Trend('leitura_ms', true);
const writes = new Trend('escrita_ms', true);
export const options = {
  vus: 20,
  duration: '60s',
  thresholds: {
    leitura_ms: ['p(95)<=800'],
    escrita_ms: ['p(95)<=1500'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate==1'],
  },
};
const headers = { Authorization: `Bearer ${fixture.token}`, 'Content-Type': 'application/json' };

export function setup() {
  const health = http.get(`${base}/healthz`);
  if (health.status !== 200 || health.json('emulador') !== true) {
    fail('Destino nao confirmado como emulador; nenhuma gravacao sera feita.');
  }
  const ready = http.get(`${base}/readyz`);
  if (ready.status !== 200) fail('Aqueca o Compose e execute o seed antes da carga.');
  const control = http.get(`${base}/v1/onboarding/acesso`, { headers });
  if (control.status !== 200 || control.json('tenant_id') !== fixture.tenant_id) {
    fail('Conta fora da empresa sintetica de carga.');
  }
}

export default function () {
  const list = http.get(`${base}/v1/unidades?limite=20`, { headers, tags: { operacao: 'leitura' } });
  reads.add(list.timings.duration);
  check(list, { 'listagem 200': response => response.status === 200 });

  // Uma chave por iteracao evita medir conflito/replay em vez de gravacao.
  const code = `k6-${fixture.run}-${__VU}-${__ITER}`;
  const unit = http.post(`${base}/v1/unidades`, JSON.stringify({
    codigo: code, nome: `Loja ${code}`, cidade: 'Cidade QA', uf: 'SP',
    ativa: true, fontes_esperadas: ['eletricidade'],
  }), { headers, tags: { operacao: 'escrita' } });
  writes.add(unit.timings.duration);
  if (!check(unit, { 'cadastro 201': response => response.status === 201 })) return;
  const unitId = unit.json('id');
  const consumption = http.post(`${base}/v1/consumos`, JSON.stringify({
    unidade_id: unitId, competencia: '2026-01', fonte_id: 'eletricidade',
    quantidade: '100', unidade_medida: 'kWh',
  }), { headers, tags: { operacao: 'escrita' } });
  writes.add(consumption.timings.duration);
  if (!check(consumption, { 'consumo 201': response => response.status === 201 })) return;
  const saved = http.get(`${base}/v1/consumos/${consumption.json('id')}`, {
    headers, tags: { operacao: 'leitura' },
  });
  reads.add(saved.timings.duration);
  check(saved, { 'consulta persistida 200': response => response.status === 200 });
  sleep(0.2);
}

export function handleSummary(data) {
  return { [__ENV.K6_SUMMARY || 'qa-results/k6-summary.json']: JSON.stringify(data, null, 2) };
}
