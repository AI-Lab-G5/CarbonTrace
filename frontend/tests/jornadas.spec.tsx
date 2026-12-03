import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { beforeEach, expect, test, vi } from 'vitest';
import type { User } from 'firebase/auth';
import { Jornadas } from '../src/components/Jornadas';
import { ApiError, request } from '../src/api';
import { MemoryRouter, Route, Routes } from 'react-router';
import { UnidadesPage } from '../src/pages/UnidadesPage';
import { ConsumosPage } from '../src/pages/ConsumosPage';
vi.mock('../src/api', async importOriginal => ({ ...await importOriginal<typeof import('../src/api')>(), request: vi.fn() }));
const api = vi.mocked(request);
const user = { uid: 'a', getIdToken: vi.fn().mockResolvedValue('token') } as unknown as User;
const empty = { itens: [], proximo_cursor: null };
beforeEach(() => { sessionStorage.clear(); api.mockReset(); api.mockResolvedValue(empty); });
function renderJornadas(path = '/unidades', expired = vi.fn(), actor = user) {
 return render(<MemoryRouter initialEntries={[path]}><Routes><Route element={<Jornadas user={actor} expired={expired}/>}><Route path="/unidades" element={<UnidadesPage/>}/><Route path="/consumos" element={<ConsumosPage/>}/></Route></Routes></MemoryRouter>);
}
test('lista vazia possui instrução e campos rotulados', async () => {
 renderJornadas();
 expect(await screen.findByText(/Nenhuma unidade encontrada/)).toBeVisible();
 for (const label of ['Nome','Cidade','UF']) expect(screen.getByLabelText(label)).toBeVisible();
 fireEvent.click(screen.getByRole('link', {name: /Consumos/}));
 for (const label of ['Loja','Competência']) expect(screen.getByLabelText(label)).toBeVisible();
 expect(screen.queryByLabelText('Fonte')).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Salvar consumo'})).toBeDisabled();
});
test('cadastro envia dados normalizados e confirma sucesso', async () => {
 renderJornadas();
 await screen.findByText(/Nenhuma unidade encontrada/);
 api.mockImplementation(async (_path, _token, options) => options?.method === 'POST' ? { id:'u', ...JSON.parse(String(options.body)) } : empty);
 fireEvent.change(screen.getByLabelText('Nome'),{target:{value:' Loja Centro '}});
 fireEvent.change(screen.getByLabelText('Cidade'),{target:{value:' Brasilia '}});
 fireEvent.change(screen.getByLabelText('UF'),{target:{value:'df'}});
 fireEvent.click(screen.getByRole('option', { name: /Distrito Federal/ }));
 fireEvent.change(screen.getByLabelText('Código da unidade'),{target:{value:'centro'}});
 fireEvent.click(screen.getByRole('button',{name:'Cadastrar'}));
 expect(await screen.findByText(/Unidade cadastrada/)).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/unidades','token',expect.objectContaining({body:JSON.stringify({codigo:'centro',nome:'Loja Centro',cidade:'Brasilia',uf:'DF',fontes_esperadas:[]})}));
});
test('401 encerra sessão e erro permite consultar novamente', async () => {
 const expired=vi.fn(); api.mockRejectedValue(Object.assign(new Error('Sessão expirada'),{status:401}));
 renderJornadas('/unidades', expired);
 await waitFor(() => expect(expired).toHaveBeenCalled());
 expect(screen.getByRole('button',{name:'Consultar novamente'})).toBeVisible();
});
test('catálogo distingue carregamento de vazio', async () => {
 renderJornadas('/consumos');
 await screen.findByText(/Cadastre uma unidade para registrar/);
 let resolve!: (value: unknown) => void;
 api.mockImplementation(async path => path.startsWith('/v1/fontes') ? new Promise(r => {resolve=r;}) : empty);
 fireEvent.change(screen.getByLabelText('Competência'),{target:{value:'2025-10'}});
 expect(screen.getByText(/Carregando fontes/)).toBeVisible();
 await waitFor(() => expect(resolve).toBeDefined()); resolve([]);
 expect(await screen.findByText(/Nenhuma fonte disponível/)).toBeVisible();
});

test('mudar competência preserva páginas de lojas carregadas', async () => {
 api.mockImplementation(async path => path.startsWith('/v1/unidades') ? {itens:[{id:'u',nome:'Loja',cidade:'X',uf:'DF'}],proximo_cursor:null} : path.startsWith('/v1/fontes') ? [] : empty);
 renderJornadas('/consumos');
 await screen.findByRole('option',{name:'Loja'});
 const before=api.mock.calls.filter(c=>c[0].startsWith('/v1/unidades')).length;
 fireEvent.change(screen.getByLabelText('Competência'),{target:{value:'2025-10'}});
 await screen.findByText(/Nenhuma fonte disponível/);
 expect(api.mock.calls.filter(c=>c[0].startsWith('/v1/unidades'))).toHaveLength(before);
});

const unitFixture = { id: 'u', nome: 'Loja Centro', cidade: 'Brasília', uf: 'DF' };
const factorFixture = { fonte_id: 'eletricidade', nome: 'Eletricidade', unidades_aceitas: ['kWh', 'MWh'], unidade_base: 'kWh', kg_co2e_por_unidade: '0.0385', teto_mensal: '999999', fonte_referencia: 'Referência original', status: 'preliminar' };
const recordFixture = { id: 'c', unidade_id: 'u', competencia: '2025-10', fonte_id: 'eletricidade', quantidade_informada: '1.5', unidade_informada: 'MWh', quantidade_convertida: '1500', unidade_base: 'kWh', fator_versao: 'v1', fator_valor: '0.0385', emissao_kg_co2e: '57.750', escopo: '2', revisao_atual: 1, status: 'ativo', criado_por_uid: 'autor-1', criado_em: '2026-01-01T09:00:00Z' };
function mockJourney(duplicate = false) {
 api.mockImplementation(async (path, _token, options) => {
  if (path.startsWith('/v1/unidades')) return { itens: [unitFixture], proximo_cursor: null };
  if (path.startsWith('/v1/fontes/versoes')) return { versao: 'v1', fatores: [factorFixture] };
  if (path.startsWith('/v1/fontes?')) return [factorFixture];
  if (path === '/v1/consumos' && options?.method === 'POST') {
   if (duplicate) throw new ApiError(409, 'Já existe');
   return recordFixture;
  }
  if (path.includes('/revisoes?')) return { ...empty, itens: [{
   ...recordFixture, revisao: 1, tipo: 'criacao', registrado_por_uid: 'autor-1', registrado_em: recordFixture.criado_em,
  }] };
  if (path.startsWith('/v1/consumos/c')) return recordFixture;
  return { itens: duplicate ? [recordFixture] : [], proximo_cursor: null };
 });
}
async function fillConsumption() {
 await screen.findByRole('option', { name: 'Loja Centro' });
 fireEvent.change(screen.getByLabelText('Loja'), { target: { value: 'u' } });
 fireEvent.change(screen.getByLabelText('Competência'), { target: { value: '2025-10' } });
 await screen.findByRole('option', { name: 'Eletricidade' });
 fireEvent.change(screen.getByLabelText('Fonte'), { target: { value: 'eletricidade' } });
 fireEvent.change(screen.getByLabelText('Quantidade'), { target: { value: '1,5' } });
 fireEvent.change(screen.getByLabelText('Medida'), { target: { value: 'MWh' } });
}

test('trocar de rota preserva filtros e rascunho sem consultar lojas novamente', async () => {
 mockJourney(); renderJornadas('/consumos'); await fillConsumption();
 const before = api.mock.calls.filter(c => c[0].startsWith('/v1/unidades')).length;
 fireEvent.click(screen.getByRole('link', { name: /Unidades/ }));
 expect(screen.queryByLabelText('Quantidade')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('link', { name: /Consumos/ }));
 expect(screen.getByLabelText('Loja')).toHaveValue('u');
 expect(screen.getByLabelText('Competência')).toHaveValue('2025-10');
 expect(screen.getByLabelText('Fonte')).toHaveValue('eletricidade');
 expect(screen.getByLabelText('Quantidade')).toHaveValue('1,5');
 expect(screen.getByLabelText('Medida')).toHaveValue('MWh');
 expect(api.mock.calls.filter(c => c[0].startsWith('/v1/unidades'))).toHaveLength(before);
});

test('salva decimal pela API, consulta fator versionado e reproduz cálculo original', async () => {
 mockJourney(); renderJornadas('/consumos'); await fillConsumption();
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 expect(await screen.findByText('✓ Consumo salvo e consultado pela API.')).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/consumos', 'token', expect.objectContaining({ method: 'POST', body: JSON.stringify({ unidade_id: 'u', competencia: '2025-10', fonte_id: 'eletricidade', quantidade: '1.5', unidade_medida: 'MWh' }) }));
 expect(screen.getByRole('region', { name: 'Resultado salvo' })).toHaveTextContent('57,750 kgCO₂e');
 expect(api).toHaveBeenCalledWith('/v1/fontes/versoes/v1', 'token', undefined);
 fireEvent.click(screen.getByRole('button', { name: 'Conferir cálculo original' }));
 expect(await screen.findByText(/Reprodução concluída/)).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/consumos/c/recalculo', 'token', { method: 'POST' });
 expect(await screen.findByText('Revisão 1 · Criação')).toBeVisible();
 expect(api.mock.calls.filter(([path]) => path.includes('/v1/consumos/c/revisoes?')).length).toBeGreaterThanOrEqual(2);
});

test('conflito no lançamento orienta abrir o consumo salvo', async () => {
 mockJourney(true); renderJornadas('/consumos'); await fillConsumption();
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 expect(await screen.findByRole('alert')).toHaveTextContent('Este consumo já existe');
 fireEvent.click(await screen.findByRole('button', { name: /Eletricidade.*outubro/ }));
 expect(await screen.findByRole('region', { name: 'Resultado salvo' })).toHaveTextContent('57,750');
 expect(api.mock.calls.filter(c => c[2]?.method === 'POST')).toHaveLength(1);
});

test('falha de consulta não afirma que a empresa não possui lojas e permite recuperar', async () => {
 api.mockImplementation(async path => {
  if (path.startsWith('/v1/unidades')) throw new Error('Serviço temporariamente indisponível.');
  return empty;
 });
 renderJornadas();
 expect(await screen.findByRole('alert')).toHaveTextContent('temporariamente indisponível');
 expect(screen.queryByText(/Nenhuma unidade encontrada/)).not.toBeInTheDocument();
 expect(screen.getByLabelText('Nome')).toBeDisabled();
 api.mockResolvedValue(empty);
 fireEvent.click(screen.getByRole('button', { name: 'Consultar novamente' }));
 expect(await screen.findByText(/Nenhuma unidade encontrada/)).toBeVisible();
 expect(screen.getByLabelText('Nome')).toBeEnabled();
});

test('quantidade inválida recebe foco, explicação local e preserva o rascunho', async () => {
 mockJourney(); renderJornadas('/consumos'); await fillConsumption();
 fireEvent.change(screen.getByLabelText('Quantidade'), { target: { value: '-1' } });
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 const quantity = screen.getByLabelText('Quantidade');
 await waitFor(() => expect(quantity).toHaveFocus());
 expect(quantity).toHaveAttribute('aria-invalid', 'true');
 expect(quantity).toHaveAccessibleDescription(/decimal não negativa/);
 expect(quantity).toHaveValue('-1');
 expect(api.mock.calls.some(c => c[2]?.method === 'POST')).toBe(false);
 fireEvent.change(quantity, { target: { value: '1,5' } });
 expect(quantity).not.toHaveAttribute('aria-invalid');
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 expect(await screen.findByText(/Consumo salvo e consultado/)).toBeVisible();
});

test('recupera coleta após recarregar e preserva cadastro ao navegar', async () => {
 mockJourney(); const first = renderJornadas('/consumos'); await fillConsumption(); first.unmount();
 renderJornadas('/consumos');
 expect(screen.getByText('Rascunho recuperado nesta aba. Confira os dados antes de salvar.')).toBeVisible();
 await screen.findByRole('option', { name: 'Eletricidade' });
 expect(screen.getByLabelText('Loja')).toHaveValue('u');
 expect(screen.getByLabelText('Competência')).toHaveValue('2025-10');
 expect(screen.getByLabelText('Quantidade')).toHaveValue('1,5');
 expect(screen.getByLabelText('Medida')).toHaveValue('MWh');
 fireEvent.click(screen.getByRole('link', { name: /Unidades/ }));
 fireEvent.change(screen.getByLabelText('Nome'), { target: { value: 'Loja em preenchimento' } });
 fireEvent.click(screen.getByRole('link', { name: /Consumos/ }));
 fireEvent.click(screen.getByRole('link', { name: /Unidades/ }));
 expect(screen.getByLabelText('Nome')).toHaveValue('Loja em preenchimento');
});

test('referência indisponível não transforma gravação confirmada em falha', async () => {
 mockJourney(); const working = api.getMockImplementation()!;
 api.mockImplementation(async (...args) => {
  if (args[0].startsWith('/v1/fontes/versoes')) throw new Error('Referência indisponível.');
  return working(...args);
 });
 renderJornadas('/consumos'); await fillConsumption();
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 expect(await screen.findByText(/Consumo salvo e consultado/)).toBeVisible();
 expect(screen.getByRole('region', { name: 'Resultado salvo' })).toHaveTextContent('57,750');
 expect(screen.getByRole('alert')).toHaveTextContent('Referência indisponível');
 api.mockImplementation(working);
 fireEvent.click(screen.getByRole('button', { name: 'Carregar referência novamente' }));
 await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
 expect(api.mock.calls.filter(c => c[2]?.method === 'POST')).toHaveLength(1);
});

test('mantém resultado confirmado quando a consulta após salvar falha', async () => {
 mockJourney(); const working = api.getMockImplementation()!;
 api.mockImplementation(async (...args) => {
  if (args[0] === '/v1/consumos/c') throw new Error('Sem conexão.');
  return working(...args);
 });
 renderJornadas('/consumos'); await fillConsumption();
 fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 expect(await screen.findByText('Consumo salvo. Não foi possível atualizar a consulta; confira os consumos salvos antes de reenviar.')).toBeVisible();
 expect(screen.getByRole('region', { name: 'Resultado salvo' })).toHaveTextContent('57,750');
 expect(api.mock.calls.filter(c => c[2]?.method === 'POST')).toHaveLength(1);
});

test('rascunho de um usuário não aparece para outra conta', async () => {
 mockJourney(); const first = renderJornadas('/consumos'); await fillConsumption(); first.unmount();
 renderJornadas('/consumos', vi.fn(), { ...user, uid: 'outra-conta' } as User);
 await screen.findByRole('option', { name: 'Loja Centro' });
 expect(screen.getByLabelText('Loja')).toHaveValue('');
 expect(screen.getByLabelText('Competência')).toHaveValue('');
 expect(screen.queryByText(/Rascunho recuperado/)).not.toBeInTheDocument();
});

test('armazenamento bloqueado não impede preencher e salvar', async () => {
 const storage = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('Bloqueado', 'SecurityError'); });
 try {
  mockJourney(); renderJornadas('/consumos'); await fillConsumption();
  fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
  expect(await screen.findByText(/Consumo salvo e consultado/)).toBeVisible();
 } finally { storage.mockRestore(); }
});

test('edita fontes e pede confirmação antes de desativar a unidade', async () => {
 const original = { ...unitFixture, codigo: 'centro', ativa: true, fontes_esperadas: ['eletricidade'] };
 api.mockImplementation(async (path, _token, options) => {
  if (options?.method === 'PATCH') return { ...original, ...JSON.parse(String(options.body)) };
  return path.startsWith('/v1/unidades') ? { ...empty, itens: [original] } : empty;
 });
 renderJornadas();
 fireEvent.click(await screen.findByRole('button', { name: 'Editar unidade' }));
 expect(screen.getByRole('checkbox', { name: 'Eletricidade' })).toBeChecked();
 fireEvent.click(screen.getByRole('checkbox', { name: 'Diesel' }));
 fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }));
 expect(await screen.findByText(/Unidade atualizada/)).toBeVisible();
 const update = api.mock.calls.find(call => call[2]?.method === 'PATCH');
 expect(update?.[0]).toBe('/v1/unidades/u');
 expect(JSON.parse(String(update?.[2]?.body))).toEqual({
  nome: 'Loja Centro', cidade: 'Brasília', uf: 'DF',
  fontes_esperadas: ['eletricidade', 'diesel'],
 });
 const trigger = screen.getByRole('button', { name: 'Desativar unidade' });
 trigger.focus();
 fireEvent.click(trigger);
 expect(await screen.findByRole('dialog', { name: 'Desativar Loja Centro?' })).toBeVisible();
 expect(screen.getByRole('button', { name: 'Voltar', exact: true })).toHaveFocus();
 expect(api.mock.calls.filter(call => call[2]?.method === 'PATCH')).toHaveLength(1);
 fireEvent.click(screen.getByRole('button', { name: 'Confirmar desativação' }));
 expect(await screen.findByText('Unidade desativada')).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/unidades/u', 'token', { method: 'PATCH', body: '{"ativa":false}' });
 expect(screen.queryByRole('button', { name: /Registrar consumo/ })).not.toBeInTheDocument();
});

test('conflito 409 no código mantém o formulário preenchido', async () => {
 api.mockImplementation(async (_path, _token, options) => {
  if (options?.method === 'POST') throw new ApiError(409, 'Código já cadastrado nesta empresa.');
  return empty;
 });
 renderJornadas();
 await screen.findByText(/Nenhuma unidade encontrada/);
 for (const [label, value] of [['Nome', 'Loja Centro'], ['Cidade', 'Brasília'], ['UF', 'DF'], ['Código da unidade', 'centro']]) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
 }
 fireEvent.click(screen.getByRole('option', { name: /Distrito Federal/ }));
 fireEvent.click(screen.getByRole('button', { name: 'Cadastrar' }));
 expect(await screen.findByRole('alert')).toHaveTextContent('Informe outro código');
 expect(screen.getByLabelText('Código da unidade')).toHaveValue('centro');
 expect(screen.getByLabelText('Nome')).toHaveValue('Loja Centro');
});

test('unidade desativada permite consultar histórico sem liberar a coleta', async () => {
 api.mockImplementation(async path => path.startsWith('/v1/unidades') ? { ...empty, itens: [{ ...unitFixture, ativa: false }] } : path.startsWith('/v1/fontes') ? [factorFixture] : empty);
 renderJornadas('/consumos');
 await screen.findByRole('option', { name: 'Loja Centro (desativada)' });
 fireEvent.change(screen.getByLabelText('Loja'), { target: { value: unitFixture.id } });
 fireEvent.change(screen.getByLabelText('Competência'), { target: { value: '2025-10' } });
 expect(await screen.findByText(/O histórico continua disponível/)).toBeVisible();
 expect(screen.queryByLabelText('Quantidade')).not.toBeInTheDocument();
 expect(screen.getByRole('button', { name: 'Salvar consumo' })).toBeDisabled();
});

test('repete uma submissão sem resposta com o mesmo UUID e usa outro UUID em uma nova submissão', async () => {
 mockJourney();
 const working = api.getMockImplementation()!;
 let writes = 0;
 api.mockImplementation(async (...args) => {
  if (args[0] === '/v1/consumos' && args[2]?.method === 'POST' && writes++ === 0) throw new ApiError(0, 'Sem conexão');
  return working(...args);
 });
 renderJornadas('/consumos'); await fillConsumption();
 const save = () => fireEvent.click(screen.getByRole('button', { name: 'Salvar consumo' }));
 save();
 expect(await screen.findByRole('alert')).toHaveTextContent('Tente novamente com os mesmos dados');
 save();
 expect(await screen.findByText(/Consumo salvo e consultado/)).toBeVisible();
 save();
 await waitFor(() => expect(writes).toBe(3));
 const keys = api.mock.calls.filter(([path]) => path === '/v1/consumos').map(([, , options]) => new Headers(options?.headers).get('Idempotency-Key'));
 expect(keys[0]).toMatch(/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/);
 expect(keys[1]).toBe(keys[0]);
 expect(keys[2]).not.toBe(keys[1]);
});

test('corrige com revisão-base, recupera conflito e cancela com motivo', async () => {
 mockJourney(true);
 const working = api.getMockImplementation()!;
 let current = recordFixture;
 let attempt = 0;
 api.mockImplementation(async (...args) => {
  if (args[0] === '/v1/consumos/c') return current;
  if (args[0].endsWith('/corrigir')) {
   if (attempt++ === 0) { current = { ...current, revisao_atual: 2 }; throw new ApiError(409, 'Revisão desatualizada'); }
   return current = { ...current, revisao_atual: 3, atualizado_por_uid: 'autor-2', atualizado_em: '2026-01-02T09:00:00Z' };
  }
  if (args[0].endsWith('/cancelar')) return current = { ...current, revisao_atual: 4, status: 'cancelado' };
  return working(...args);
 });
 renderJornadas('/consumos');
 fireEvent.click(await screen.findByRole('button', { name: /Eletricidade.*outubro/ }));
 const correct = async () => {
  fireEvent.click(await screen.findByRole('button', { name: 'Corrigir consumo' }));
  fireEvent.change(screen.getByLabelText('Quantidade corrigida'), { target: { value: '2' } });
  fireEvent.change(screen.getByLabelText('Motivo'), { target: { value: 'Conta revisada' } });
  fireEvent.click(screen.getByRole('button', { name: 'Salvar correção' }));
 };
 await correct();
 expect(await screen.findByText(/Recarregue os dados/)).toBeVisible();
 fireEvent.click(screen.getByRole('button', { name: 'Recarregar dados do lançamento' }));
 await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
 expect(screen.getByText('Revisão 2')).toBeVisible();
 await correct();
 expect(await screen.findByText('Revisão 3')).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/consumos/c/corrigir', 'token', expect.objectContaining({
  headers: { 'Idempotency-Key': expect.any(String) },
  body: JSON.stringify({ motivo: 'Conta revisada', revisao_base: 2, quantidade: '2', unidade_medida: 'MWh' }),
 }));
 await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
 fireEvent.click(screen.getByText(/Rastreabilidade do cálculo/));
 expect(screen.getByText('autor-2')).toBeVisible();
 fireEvent.click(screen.getByRole('button', { name: 'Cancelar lançamento' }));
 expect(screen.getByText(/cancelamento é irreversível/)).toBeVisible();
 expect(screen.getByLabelText('Motivo')).toBeRequired();
 fireEvent.change(screen.getByLabelText('Motivo'), { target: { value: 'Conta duplicada' } });
 fireEvent.click(screen.getByRole('button', { name: 'Confirmar cancelamento' }));
 expect(await screen.findByText(/Lançamento cancelado/, { selector: '.result-card > p' })).toBeVisible();
 expect(api).toHaveBeenCalledWith('/v1/consumos/c/cancelar', 'token', expect.objectContaining({
  body: JSON.stringify({ motivo: 'Conta duplicada', revisao_base: 3 }),
  headers: { 'Idempotency-Key': expect.any(String) },
 }));
});
