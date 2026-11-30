import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import type { User } from 'firebase/auth';
import { beforeEach, expect, test, vi } from 'vitest';
import { ApiError, request } from '../src/api';
import { DashboardPage } from '../src/pages/DashboardPage';

vi.mock('../src/api', async importOriginal => ({
  ...await importOriginal<typeof import('../src/api')>(),
  request: vi.fn(),
}));

const api = vi.mocked(request);
const user = { getIdToken: async () => 'test-token' } as unknown as User;
const first = '2026-01_v001';
const latest = {
  id: first, versao: 1, competencia: '2026-01', total_kg_co2e: '400.000',
  por_regiao: [{ regiao: 'DF', emissao_kg_co2e: '200' }, { regiao: 'GO', emissao_kg_co2e: '200' }],
  por_escopo: [{ escopo: '2', emissao_kg_co2e: '400' }],
};
const unit = {
  unidade_id: 'u1', unidade_nome: 'Loja Centro', regiao: 'DF', posicao: 2,
  fontes_lancadas: 1, unidade_ativa: true, emissao_kg_co2e: '100',
};
const comparison = {
  disponivel: true, motivo: null, mediana_kg_co2e: '100', elegiveis: 3,
  linhas: [{ unidade_id: 'u1', alerta: false, desvio_percentual: '50.000' }],
};
function setup() {
  render(<DashboardPage user={user} expired={vi.fn()}/>);
  const month = screen.getByLabelText('Competência');
  fireEvent.change(month, { target: { value: '2026-01' } });
  return month;
}
beforeEach(() => { api.mockReset(); });

test('consulta agregado, versão, comparação e páginas sem recalcular os totais', async () => {
  api.mockImplementation(async path => {
    if (path.startsWith('/v1/agregados')) return latest;
    if (path.startsWith('/v1/snapshots?')) return { itens: [latest], proximo_cursor: null };
    if (path === `/v1/snapshots/${first}`) return latest;
    if (path.endsWith('/comparacao')) return comparison;
    if (path.includes('unidade_id=u2')) {
      return { itens: [{
        ...unit, unidade_id: 'u2', unidade_nome: 'Loja Sul', emissao_kg_co2e: '0',
        fontes_esperadas: ['eletricidade', 'diesel'], fontes_faltantes: ['diesel'],
      }], proximo_cursor: null };
    }
    if (path.includes('cursor=u1')) {
      return { itens: [{ ...unit, unidade_id: 'u2', unidade_nome: 'Loja Sul', emissao_kg_co2e: '0' }], proximo_cursor: null };
    }
    if (path.includes('/unidades?')) return { itens: [unit], proximo_cursor: 'u1' };
    throw new Error('Rota inesperada');
  });
  setup();
  const units = await screen.findByRole('heading', { name: 'Ranking e pendências por unidade' });
  const listSection = within(units.closest('section')!);
  expect(await listSection.findByText(/Loja Centro/ , { selector: 'strong' })).toBeVisible();
  expect(screen.getByText('Total do recorte').parentElement).toHaveTextContent('400,000 kgCO₂e');
  expect(screen.getByText('Mediana').parentElement).toHaveTextContent('100,000 kgCO₂e');
  expect(listSection.getByText(/Sem alerta.*50,000%/)).toBeVisible();
  fireEvent.change(screen.getByLabelText('Região'), { target: { value: 'DF' } });
  fireEvent.click(await screen.findByRole('button', { name: 'Próxima página de unidades' }));
  expect(await screen.findByText('0,000 kgCO₂e')).toBeVisible();
  expect(screen.queryByText('Coleta ausente')).not.toBeInTheDocument();
  expect(screen.getByText('Total do recorte').parentElement).toHaveTextContent('400,000 kgCO₂e');
  expect(api).toHaveBeenCalledWith(`/v1/snapshots/${first}/unidades?limite=20&regiao=DF&cursor=u1`, 'test-token', expect.anything());
  fireEvent.click(screen.getByRole('button', { name: 'Filtrar unidade Loja Sul' }));
  expect(await screen.findByText(/Fontes faltantes: Diesel/)).toBeVisible();
  expect(api).toHaveBeenCalledWith(`/v1/snapshots/${first}/unidades?limite=20&regiao=DF&unidade_id=u2`, 'test-token', expect.anything());
  expect(screen.getByRole('button', { name: 'Limpar filtro de unidade' })).toBeVisible();
  fireEvent.change(screen.getByLabelText('Snapshot'), { target: { value: first } });
  await waitFor(() => expect(api).toHaveBeenCalledWith(`/v1/snapshots/${first}`, 'test-token', expect.anything()));
  expect(api.mock.calls.every(call => !call[2]?.method)).toBe(true);
});

test('descarta resposta tardia quando troca de competência', async () => {
  let finishJanuary!: (data: unknown) => void;
  api.mockImplementation(async path => {
    if (path.startsWith('/v1/snapshots?')) return { itens: [], proximo_cursor: null };
    if (path.includes('/agregados?competencia=2026-01')) return new Promise(resolve => { finishJanuary = resolve; });
    throw new ApiError(404, 'Nenhum snapshot');
  });
  const month = setup();
  await waitFor(() => expect(finishJanuary).toBeDefined());
  fireEvent.change(month, { target: { value: '2026-02' } });
  expect(await screen.findByText(/Nenhum snapshot gerado/)).toBeVisible();
  await act(async () => finishJanuary(latest));
  expect(screen.queryByText('Total do recorte')).not.toBeInTheDocument();
  expect(month).toHaveValue('2026-02');
  const oldRequest = api.mock.calls.find(([path]) => path.includes('/agregados?competencia=2026-01'));
  expect(oldRequest?.[2]?.signal?.aborted).toBe(true);
});
