import { useEffect, useRef, useState, useCallback } from 'react';
import { useNavigationType, useSearchParams } from 'react-router';
import type { User } from 'firebase/auth';
import { ApiError, request } from '@/api';
import { StatusIcon } from '@/components/StatusIcon';
import { FormFeedback } from '@/components/FormFeedback';
import { SnapshotExports } from '@/components/dashboard/SnapshotExports';
import { DashboardFilters, DashboardPanel, type Selection } from '@/components/dashboard/DashboardPanel';
import type { Pagina, Snapshot, SnapshotSummary, SnapshotComparison, SnapshotUnit } from '@/types/api';
import { formatDecimal } from '@/utils/decimal';
import { periodName, sourceName } from '@/utils/presentation';

type PageSize = '20' | '100';

function PageSizeControl({ value, onChange, label }: { value: PageSize; onChange: (value: PageSize) => void; label: string }) {
  return <label>{label}<select value={value} onChange={event => onChange(event.target.value === '100' ? '100' : '20')}>
    <option value="20">20</option>
    <option value="100">100</option>
  </select></label>;
}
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
  const [urlParams, setUrlParams] = useSearchParams();
  const navigation = useNavigationType();
  const [params, setParams] = useState(urlParams);
  const [lastExternal, setLastExternal] = useState(urlParams);
  if (navigation !== 'REPLACE' && urlParams !== lastExternal) {
    setLastExternal(urlParams);
    setParams(urlParams);
  }

  function updateParams(next: URLSearchParams) {
    setParams(next);
    setUrlParams(next, { replace: true });
  }
  const month = params.get('competencia') ?? '';
  const snapshot = params.get('snapshot') ?? '';
  const region = params.get('regiao') ?? '';
  const unit = params.get('unidade') ?? '';

  function selectMonth(value: string) {
    updateParams(new URLSearchParams(value ? { competencia: value } : {}));
  }
  function selectSnapshot(value: string) {
    updateParams(new URLSearchParams(value ? { competencia: month, snapshot: value } : { competencia: month }));
  }
  function selectFilter(name: 'regiao' | 'unidade', value: string) {
    const next = new URLSearchParams(params);
    if (name === 'regiao') next.delete('unidade');
    if (value) next.set(name, value);
    else next.delete(name);
    updateParams(next);
  }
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
      <DashboardFilters value={{ ...initialSelection, month }} onChange={value => selectMonth(value.month)}/>
      {!month && <p>Escolha a competência para consultar os snapshots da sua empresa.</p>}
    </section>
    {month && <DashboardMonth key={month} month={month} read={read} user={user} expired={expired}
      selection={{ month, snapshot, region, unit }} onSnapshot={selectSnapshot} onFilter={selectFilter}/>}
  </>;
}

function DashboardMonth({ month, read, user, expired, selection, onSnapshot, onFilter }: {
  month: string; read: ReadApi; user: User; expired: () => void; selection: Selection;
  onSnapshot: (id: string) => void; onFilter: (name: 'regiao' | 'unidade', value: string) => void;
}) {
  const [listSize, setListSize] = useState<PageSize>('20');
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
      onSnapshot(response.snapshot.id);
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
      <SnapshotPicker key={JSON.stringify([listCursor, listSize, generation])} month={month} read={read} cursor={listCursor}
        snapshot={selection.snapshot} onSelect={onSnapshot} onPage={setListCursor} pageSize={listSize}/>
      <PageSizeControl label="Snapshots por página" value={listSize} onChange={value => { setListSize(value); setListCursor(''); }}/>
      <button className="btn ghost" type="button" disabled={generating} onClick={() => void generate()}>
        {generating ? 'Gerando snapshot…' : 'Gerar/Atualizar snapshot'}
      </button>
      {generationMessage && <p role="status"><StatusIcon kind="success"/>{generationMessage}</p>}
      <FormFeedback message={generationError}/>
    </section>
    <SnapshotResult key={JSON.stringify([selection.snapshot, generation])} selection={selection} read={read} onFilter={onFilter} user={user} expired={expired}/>
  </>;
}

function SnapshotPicker({ month, read, cursor, snapshot, onSelect, onPage, pageSize }: {
  month: string; read: ReadApi; cursor: string; snapshot: string; pageSize: PageSize;
  onSelect: (id: string) => void; onPage: (cursor: string) => void;
}) {
  const params = new URLSearchParams({ competencia: month, limite: pageSize });
  if (cursor) params.set('cursor', cursor);
  const { result, retry } = useDashboardQuery<Pagina<SnapshotSummary>>(`/v1/snapshots?${params}`, read);
  const options = result.phase === 'ready' ? result.data?.itens ?? [] : [];
  return <>
    <label>Snapshot<select aria-label="Snapshot" value={snapshot} onChange={event => onSelect(event.target.value)}>
      <option value="">Versão mais recente</option>
      {snapshot && !options.some(item => item.id === snapshot) && <option value={snapshot}>{snapshot}</option>}
      {options.map(item => <option key={item.id} value={item.id}>Versão {item.versao} · {item.id}</option>)}
    </select></label>
    {result.phase === 'loading' && <p role="status"><span className="spinner small-spinner" aria-hidden="true"/> Carregando versões salvas…</p>}
    {result.phase === 'error' && <FormFeedback message={result.message} retry={retry}/>}
    <div className="auth-actions">
      {cursor && <button className="btn ghost" onClick={() => onPage('')}>Primeira página de snapshots</button>}
      {result.phase === 'ready' && result.data?.proximo_cursor &&
        <button className="btn ghost" onClick={() => onPage(result.data!.proximo_cursor!)}>Mais snapshots</button>}
    </div>
  </>;
}

function SnapshotResult({ selection, read, onFilter, user, expired }: {
  user: User; expired: () => void;
  selection: Selection; read: ReadApi; onFilter: (name: 'regiao' | 'unidade', value: string) => void;
}) {
  const { month, snapshot: snapshotId, region, unit } = selection;
  const path = snapshotId ? `/v1/snapshots/${encodeURIComponent(snapshotId)}` : `/v1/agregados?${new URLSearchParams({ competencia: month })}`;
  const { result, retry } = useDashboardQuery<Snapshot>(path, read, !snapshotId);
  if (result.phase === 'error') return <section className="card"><FormFeedback message={result.message} retry={retry}/></section>;
  if (result.phase === 'loading') return <section className="card"><DashboardPanel state={{ kind: 'loading' }} retry={retry}/></section>;
  if (!result.data) return <section className="card"><p role="status"><StatusIcon/>Nenhum snapshot gerado para esta competência. Use “Gerar/Atualizar snapshot” para criar o consolidado.</p></section>;
  const snapshot = result.data;
  return <section className="card" aria-labelledby="snapshot-result-heading">
    <h2 id="snapshot-result-heading">Resumo do snapshot</h2>
    <label>Região<select value={region} onChange={event => onFilter('regiao', event.target.value)}>
      <option value="">Todas as regiões</option>
      {(snapshot.regioes_disponiveis ?? snapshot.por_regiao.map(item => item.regiao)).map(value => <option key={value} value={value}>{regionName(value)}</option>)}
    </select></label>
    <p className="nota">Os filtros alteram as linhas de unidades. Totais e mediana abrangem o snapshot inteiro.</p>
    <SnapshotExports key={`export-${snapshot.id}`} id={snapshot.id} user={user} expired={expired}/>
    {snapshot.tem_fator_preliminar && <p className="nota">O snapshot usa fator de emissão preliminar.</p>}
    <SnapshotData key={snapshot.id} snapshot={snapshot} read={read} region={region} unit={unit} onUnit={value => onFilter('unidade', value)}/>
  </section>;
}

function SnapshotData({ snapshot, region, read, unit, onUnit }: {
  snapshot: Snapshot; region: string; read: ReadApi; unit: string; onUnit: (id: string) => void;
}) {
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
    <SnapshotUnits key={JSON.stringify([region, unit])} base={base} region={region} read={read} comparison={comparison} unit={unit} onUnit={onUnit}/>
  </>;
}

function SnapshotUnits({ base, region, read, comparison, unit, onUnit }: {
  base: string; region: string; read: ReadApi; comparison: SnapshotComparison | null;
  unit: string; onUnit: (id: string) => void;
}) {
  const [cursor, setCursor] = useState('');
  const [pageSize, setPageSize] = useState<PageSize>('20');
  return <>
    {unit && <button className="btn ghost" onClick={() => onUnit('')}>Limpar filtro de unidade</button>}
    <PageSizeControl label="Unidades por página" value={pageSize} onChange={value => { setPageSize(value); setCursor(''); }}/>
    <UnitsPage key={JSON.stringify([cursor, pageSize])}
      base={base} region={region} read={read} comparison={comparison} pageSize={pageSize}
      cursor={cursor} onPage={setCursor} unit={unit} onSelect={onUnit}/>
  </>;
}

function UnitsPage({ base, region, read, comparison, cursor, onPage, unit, onSelect, pageSize }: {
  base: string; region: string; read: ReadApi; comparison: SnapshotComparison | null;
  cursor: string; onPage: (cursor: string) => void;
  unit: string; onSelect: (id: string) => void; pageSize: PageSize;
}) {
  const query = new URLSearchParams({ limite: pageSize });
  if (region) query.set('regiao', region);
  if (unit) query.set('unidade_id', unit);
  if (cursor) query.set('cursor', cursor);
  const { result, retry } = useDashboardQuery<Pagina<SnapshotUnit>>(`${base}/unidades?${query}`, read);
  const rows = result.phase === 'ready' ? result.data?.itens ?? [] : [];
  const comparisons = new Map(comparison?.linhas.map(item => [item.unidade_id, item]));
  const next = result.phase === 'ready' ? result.data?.proximo_cursor : null;
  return <section className="dashboard-group">
    <h3>Ranking e pendências por unidade</h3>
    {result.phase === 'loading' && <p role="status"><span className="spinner small-spinner" aria-hidden="true"/> Carregando unidades do snapshot…</p>}
    {result.phase === 'error' && <FormFeedback message={result.message} retry={retry}/>}
    {result.phase === 'ready' && !rows.length && <p role="status"><StatusIcon/>Nenhuma unidade encontrada para este recorte.</p>}
    <ul className="dashboard-ranking snapshot-units">
      {rows.map(row => {
        const item = comparisons.get(row.unidade_id);
        const missing = row.fontes_lancadas === 0;
        const pending = row.fontes_faltantes ?? row.pendencias ?? [];
        return <li key={row.unidade_id}>
          <strong>{row.posicao == null ? row.unidade_nome : `${row.posicao}º · ${row.unidade_nome}`}</strong>
          {!unit && <button className="text-link" type="button" onClick={() => onSelect(row.unidade_id)}
            aria-label={`Filtrar unidade ${row.unidade_nome}`}>Filtrar unidade</button>}
          <span>{regionName(row.regiao)} · {row.unidade_ativa ? 'Ativa' : 'Desativada'}</span>
          <span>{missing ? 'Coleta ausente' : `${formatDecimal(row.emissao_kg_co2e, 3)} kgCO₂e`}</span>
          {pending.length > 0 && <p><StatusIcon kind="warning"/>{row.parcial ? 'Coleta parcial · ' : ''}Fontes faltantes: {pending.map(sourceName).join(', ')}</p>}
          {row.fontes_faltantes == null && <p><StatusIcon/>Completude indisponível nesta versão</p>}
          {row.fontes_esperadas?.length === 0 && <p><StatusIcon/>Nenhuma fonte esperada configurada neste snapshot</p>}
          {row.regiao === '--' && <p><StatusIcon kind="warning"/>Pendência cadastral</p>}
          {item && comparison?.disponivel
            ? <p><StatusIcon kind={item.alerta ? 'warning' : 'success'}/>{item.alerta ? 'Atenção' : 'Sem alerta'} · Desvio: {item.desvio_percentual.replace('.', ',')}%</p>
            : <p><StatusIcon/>Comparação indisponível para a unidade</p>}
        </li>;
      })}
    </ul>
    <div className="auth-actions">
      {cursor && <button className="btn ghost" onClick={() => onPage('')}>Primeira página de unidades</button>}
      {next && <button className="btn ghost" onClick={() => onPage(next)}>Próxima página de unidades</button>}
    </div>
  </section>;
}
