import { useEffect, useRef, useState, useCallback } from 'react';
import type { User } from 'firebase/auth';
import { ApiError, request } from '@/api';
import { FormFeedback } from '@/components/FormFeedback';
import { DashboardFilters, DashboardPanel, type Selection } from '@/components/dashboard/DashboardPanel';
import type { Pagina } from '@/types/api';
import type { Snapshot, SnapshotSummary, SnapshotComparison, SnapshotUnit } from '@/types/dashboard';
import { formatDecimal } from '@/utils/decimal';
import { periodName, sourceName } from '@/utils/presentation';

const pageSize = '20';
const initialSelection: Selection = { month: '', unit: '', region: '', snapshot: '' };
const regionName = (region: string) => region === '--' ? 'Sem região / UF pendente' : region;

type Query<T> =
  | { phase: 'loading' }
  | { phase: 'error'; message: string }
  | { phase: 'ready'; data: T };

function useDashboardQuery<T>(path: string, read: ReadApi, allowMissing = false) {
  const [result, setResult] = useState<Query<T | null>>({ phase: 'loading' });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    void read<T>(path, controller.signal).then(data => {
      if (!controller.signal.aborted) setResult({ phase: 'ready', data });
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      if (allowMissing && error instanceof ApiError && error.status === 404) {
        setResult({ phase: 'ready', data: null });
      } else {
        setResult({ phase: 'error', message: error instanceof Error ? error.message : 'Não foi possível consultar os dados.' });
      }
    });
    return () => controller.abort();
  }, [path, read, allowMissing, attempt]);
  function retry() {
    setResult({ phase: 'loading' });
    setAttempt(previous => previous + 1);
  }
  return { result, retry };
}

type ReadApi = <T>(path: string, signal: AbortSignal) => Promise<T>;

export function DashboardPage({ user, expired }: { user: User; expired: () => void }) {
  const [month, setMonth] = useState('');
  const read = useCallback<ReadApi>(async (path, signal) => {
    try {
      return await request(path, await user.getIdToken(), { signal });
    } catch (error) {
      if (!signal.aborted && error instanceof ApiError && error.status === 401) expired();
      throw error;
    }
  }, [user, expired]);
  return <>
    <section className="card">
      <DashboardFilters value={{ ...initialSelection, month }} onChange={value => setMonth(value.month)}/>
      {!month && <p>Escolha a competência para consultar os snapshots da sua empresa.</p>}
    </section>
    {month && <DashboardMonth key={month} month={month} read={read} user={user} expired={expired}/>}
  </>;
}

function DashboardMonth({ month, read, user, expired }: { month: string; read: ReadApi; user: User; expired: () => void }) {
  const [snapshot, setSnapshot] = useState('');
  const [listCursor, setListCursor] = useState('');
  const [generation, setGeneration] = useState(0);
  const [generationError, setGenerationError] = useState('');
  const [generationMessage, setGenerationMessage] = useState('');
  const [generating, setGenerating] = useState(false);
  const write = useRef<AbortController | null>(null);
  useEffect(() => () => write.current?.abort(), []);

  async function generate() {
    if (write.current) return;
    const controller = new AbortController();
    write.current = controller;
    setGenerationError('');
    setGenerationMessage('');
    setGenerating(true);
    try {
      const response = await request<{ criado: boolean; snapshot: Snapshot }>('/v1/snapshots', await user.getIdToken(), {
        method: 'POST',
        body: JSON.stringify({ competencia: month }),
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      setSnapshot(response.snapshot.id);
      setListCursor('');
      setGeneration(value => value + 1);
      setGenerationMessage(response.criado ? 'Snapshot gerado.' : 'Snapshot existente reutilizado.');
    } catch (error) {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && error.status === 401) expired();
      else setGenerationError(error instanceof Error ? error.message : 'Não foi possível gerar o snapshot.');
    } finally {
      if (!controller.signal.aborted) {
        write.current = null;
        setGenerating(false);
      }
    }
  }

  return <>
    <section className="card" aria-label="Versões do consolidado">
      <SnapshotPicker key={JSON.stringify([listCursor, generation])} month={month} read={read} cursor={listCursor}
        snapshot={snapshot} onSelect={setSnapshot} onPage={setListCursor}/>
      <button className="btn ghost" type="button" disabled={generating} onClick={() => void generate()}>
        {generating ? 'Gerando snapshot…' : 'Gerar snapshot da competência'}
      </button>
      {generationMessage && <p role="status">{generationMessage}</p>}
      <FormFeedback message={generationError}/>
    </section>
    <SnapshotResult key={JSON.stringify([snapshot, generation])} month={month} snapshotId={snapshot} read={read}/>
  </>;
}

function SnapshotPicker({ month, read, cursor, snapshot, onSelect, onPage }: {
  month: string; read: ReadApi; cursor: string; snapshot: string;
  onSelect: (id: string) => void; onPage: (cursor: string) => void;
}) {
  const params = new URLSearchParams({ competencia: month, limite: pageSize });
  if (cursor) params.set('cursor', cursor);
  const { result, retry } = useDashboardQuery<Pagina<SnapshotSummary>>(`/v1/snapshots?${params}`, read);
  const options = result.phase === 'ready' ? result.data?.itens ?? [] : [];
  return <>
    <label>Snapshot<select value={snapshot} onChange={event => onSelect(event.target.value)}>
      <option value="">Versão mais recente</option>
      {snapshot && !options.some(item => item.id === snapshot) && <option value={snapshot}>{snapshot}</option>}
      {options.map(item => <option key={item.id} value={item.id}>Versão {item.versao} · {item.id}</option>)}
    </select></label>
    {result.phase === 'loading' && <p role="status">Carregando versões salvas…</p>}
    {result.phase === 'error' && <FormFeedback message={result.message} retry={retry}/>}
    <div className="auth-actions">
      {cursor && <button className="btn ghost" onClick={() => onPage('')}>Primeira página de snapshots</button>}
      {result.phase === 'ready' && result.data?.proximo_cursor &&
        <button className="btn ghost" onClick={() => onPage(result.data!.proximo_cursor!)}>Mais snapshots</button>}
    </div>
  </>;
}

function SnapshotResult({ month, snapshotId, read }: { month: string; snapshotId: string; read: ReadApi }) {
  const path = snapshotId ? `/v1/snapshots/${encodeURIComponent(snapshotId)}` : `/v1/agregados?${new URLSearchParams({ competencia: month })}`;
  const { result, retry } = useDashboardQuery<Snapshot>(path, read, !snapshotId);
  const [region, setRegion] = useState('');
  if (result.phase === 'error') return <section className="card"><FormFeedback message={result.message} retry={retry}/></section>;
  if (result.phase === 'loading') return <section className="card"><DashboardPanel state={{ kind: 'loading' }} retry={retry}/></section>;
  if (!result.data) return <section className="card"><p role="status">Nenhum snapshot gerado para esta competência. Use “Gerar snapshot da competência” para criar o consolidado.</p></section>;
  const snapshot = result.data;
  return <section className="card">
    <label>Região<select value={region} onChange={event => setRegion(event.target.value)}>
      <option value="">Todas as regiões</option>
      {(snapshot.regioes_disponiveis ?? snapshot.por_regiao.map(item => item.regiao)).map(value => <option key={value} value={value}>{regionName(value)}</option>)}
    </select></label>
    <p className="nota">Os filtros alteram as linhas de unidades. Totais e mediana abrangem o snapshot inteiro.</p>
    <SnapshotData key={snapshot.id} snapshot={snapshot} read={read} region={region}/>
  </section>;
}

function SnapshotData({ snapshot, region, read }: { snapshot: Snapshot; region: string; read: ReadApi }) {
  const base = `/v1/snapshots/${encodeURIComponent(snapshot.id)}`;
  const { result, retry } = useDashboardQuery<SnapshotComparison>(`${base}/comparacao`, read);
  const comparison = result.phase === 'ready' ? result.data : null;
  return <>
    <DashboardPanel state={{ kind: 'ready', data: {
      context: `${periodName(snapshot.competencia)} · versão ${snapshot.versao} · Todas as unidades e regiões do snapshot`,
      coverage: snapshot.unidades_pendentes == null
        ? 'Este snapshot não registra a completude por fonte esperada.'
        : `${snapshot.unidades_pendentes} unidade(s) com coleta pendente nas fontes configuradas.`,
      partial: snapshot.unidades_pendentes == null ? null : snapshot.unidades_pendentes > 0,
      total: snapshot.total_kg_co2e,
      median: comparison?.disponivel ? comparison.mediana_kg_co2e : null,
      medianReason: comparison?.motivo ?? (result.phase === 'loading' ? 'carregando comparação' : 'comparação ainda não carregada'),
      regions: snapshot.por_regiao.map(item => ({ label: regionName(item.regiao), amount: item.emissao_kg_co2e })),
      scopes: snapshot.por_escopo.map(item => ({ label: `Escopo ${item.escopo}`, amount: item.emissao_kg_co2e })),
      months: [{ label: periodName(snapshot.competencia), amount: snapshot.total_kg_co2e }],
      units: [], pending: [],
    } }} retry={retry} summaryOnly/>
    {result.phase === 'error' && <FormFeedback message={result.message} retry={retry}/>}
    <SnapshotUnits key={region} base={base} region={region} read={read} comparison={comparison}/>
  </>;
}

function SnapshotUnits({ base, region, read, comparison }: {
  base: string; region: string; read: ReadApi; comparison: SnapshotComparison | null;
}) {
  const [selection, setSelection] = useState<SnapshotUnit | null>(null);
  const [cursor, setCursor] = useState('');
  function select(unit: SnapshotUnit | null) {
    setSelection(unit);
    setCursor('');
  }
  return <>
    {selection && <p role="status">Unidade selecionada: {selection.unidade_nome}</p>}
    {selection && <button className="btn ghost" onClick={() => select(null)}>Limpar filtro de unidade</button>}
    <UnitsPage key={JSON.stringify([cursor, selection?.unidade_id])}
      base={base} region={region} read={read} comparison={comparison}
      cursor={cursor} onPage={setCursor} unit={selection} onSelect={select}/>
  </>;
}

function UnitsPage({ base, region, read, comparison, cursor, onPage, unit, onSelect }: {
  base: string; region: string; read: ReadApi; comparison: SnapshotComparison | null;
  cursor: string; onPage: (cursor: string) => void;
  unit: SnapshotUnit | null; onSelect: (unit: SnapshotUnit) => void;
}) {
  const query = new URLSearchParams({ limite: pageSize });
  if (region) query.set('regiao', region);
  if (unit) query.set('unidade_id', unit.unidade_id);
  if (cursor) query.set('cursor', cursor);
  const { result, retry } = useDashboardQuery<Pagina<SnapshotUnit>>(`${base}/unidades?${query}`, read);
  const rows = result.phase === 'ready' ? result.data?.itens ?? [] : [];
  const comparisons = new Map(comparison?.linhas.map(item => [item.unidade_id, item]));
  const next = result.phase === 'ready' ? result.data?.proximo_cursor : null;
  return <section className="dashboard-group">
    <h3>Ranking e pendências por unidade</h3>
    {result.phase === 'loading' && <p role="status">Carregando unidades do snapshot…</p>}
    {result.phase === 'error' && <FormFeedback message={result.message} retry={retry}/>}
    {result.phase === 'ready' && !rows.length && <p role="status">Nenhuma unidade encontrada para este recorte.</p>}
    <ul className="dashboard-ranking snapshot-units">
      {rows.map(row => {
        const item = comparisons.get(row.unidade_id);
        const missing = row.fontes_lancadas === 0;
        return <li key={row.unidade_id}>
          <strong>{row.posicao == null ? row.unidade_nome : `${row.posicao}º · ${row.unidade_nome}`}</strong>
          {!unit && <button className="text-link" type="button" onClick={() => onSelect(row)}
            aria-label={`Filtrar unidade ${row.unidade_nome}`}>Filtrar esta unidade</button>}
          <span>{regionName(row.regiao)} · {row.unidade_ativa ? 'Ativa' : 'Desativada'}</span>
          <span>{missing ? 'Coleta ausente' : `${formatDecimal(row.emissao_kg_co2e, 3)} kgCO₂e`}</span>
          {Boolean(row.fontes_faltantes?.length) && <p>⚠ Fontes faltantes: {row.fontes_faltantes?.map(sourceName).join(', ')}</p>}
          {row.fontes_faltantes == null && <p>ⓘ Completude indisponível nesta versão</p>}
          {row.fontes_esperadas?.length === 0 && <p>ⓘ Nenhuma fonte esperada configurada neste snapshot</p>}
          {row.regiao === '--' && <p>⚠ Pendência cadastral</p>}
          {item && comparison?.disponivel
            ? <p>{item.alerta ? '⚠ Atenção' : '✓ Sem alerta'} · Desvio: {item.desvio_percentual.replace('.', ',')}%</p>
            : <p>ⓘ Comparação indisponível para a unidade</p>}
        </li>;
      })}
    </ul>
    <div className="auth-actions">
      {cursor && <button className="btn ghost" onClick={() => onPage('')}>Primeira página de unidades</button>}
      {next && <button className="btn ghost" onClick={() => onPage(next)}>Próxima página de unidades</button>}
    </div>
  </section>;
}
