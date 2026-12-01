import { useJornadasContext } from '@/hooks/useJornadasContext';
import { formatDecimal } from '@/utils/decimal';
import { periodName, sourceName } from '@/utils/presentation';
import { FormFeedback } from '@/components/FormFeedback';
import { ActionDialog } from '@/components/ActionDialog';
import type { Revisao } from '@/types/api';
import { useEffect, useRef, useState } from 'react';

function RecordedDate({ value }: { value?: string | null }) {
  const date = value ? new Date(value) : null;
  if (!value || !date || Number.isNaN(date.getTime())) return <>Não registrada</>;
  const formatted = new Intl.DateTimeFormat('pt-BR', {
    dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
  }).format(date);
  return <time dateTime={value}>{formatted} (horário de Brasília)</time>;
}

function RevisionHistory({ id }: { id: string }) {
  const { readHistory } = useJornadasContext();
  const [revisions, setRevisions] = useState<Revisao[]>([]);
  const [page, setPage] = useState({ cursor: '', attempt: 0 });
  const [next, setNext] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    void readHistory(id, controller.signal, page.cursor).then(data => {
      if (controller.signal.aborted) return;
      setRevisions(current => page.cursor ? [...current, ...data.itens] : data.itens);
      setNext(data.proximo_cursor);
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) setError(error instanceof Error ? error.message : 'Não foi possível consultar o histórico.');
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false);
    });
    return () => controller.abort();
  }, [id, page, readHistory]);

  function load(cursor: string) {
    setLoading(true);
    setError('');
    setPage(current => ({ cursor, attempt: current.attempt + 1 }));
  }
  const labels = { criacao: 'Criação', correcao: 'Correção', cancelamento: 'Cancelamento' };
  return <section aria-label="Histórico de revisões">
    <h3>Histórico de revisões</h3>
    {loading && <p role="status"><span className="spinner small-spinner" aria-hidden="true"/> Carregando revisões…</p>}
    <FormFeedback message={error} retry={() => load(page.cursor)}/>
    {!loading && !error && !revisions.length && <p>Nenhuma revisão registrada para este lançamento.</p>}
    {revisions.length > 0 && <ol className="record-list">
      {revisions.map(item => <li key={item.revisao}>
        <strong>Revisão {item.revisao} · {labels[item.tipo]}</strong>
        <p>{formatDecimal(item.quantidade_informada)} {item.unidade_informada} · {formatDecimal(item.emissao_kg_co2e, 3)} kgCO₂e{item.motivo && ` · ${item.motivo}`}</p>
        <p>{item.registrado_por_uid} · <RecordedDate value={item.registrado_em}/></p>
      </li>)}
    </ol>}
    {next && !error && <button type="button" className="btn ghost" disabled={loading} onClick={() => load(next)}>Mais revisões</button>}
  </section>;
}

export function ResultadoConsumo() {
  const j = useJornadasContext();
  const result = j.result;
  const panel = useRef<HTMLElement>(null);
  const [change, setChange] = useState<'corrigir' | 'cancelar'>();
  const resultId = result?.id;
  useEffect(() => { if (resultId) panel.current?.focus(); }, [resultId]);
  if (!result) return null;

  function closeChange() {
    setChange(undefined);
    if (!j.changeConflict) j.clearChangeFeedback();
  }

  function finishChange() {
    setChange(undefined);
    requestAnimationFrame(() => {
      if (!panel.current?.contains(document.activeElement)) panel.current?.focus();
    });
  }
  return <section ref={panel} tabIndex={-1} key={result.id} className="card result-card route-enter" aria-label="Resultado salvo">
    <h2>Resultado salvo</h2>
    <p>Revisão {result.revisao_atual ?? 1}{result.status === 'cancelado' && <> · <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/></svg> Lançamento cancelado</>}</p>
    <p className="result-context">{j.units.find(u => u.id === result.unidade_id)?.nome || result.unidade_id} / {periodName(result.competencia)} / {sourceName(result.fonte_id)}</p>
    <p className="emission-total">{formatDecimal(result.emissao_kg_co2e, 3)} <span>kgCO₂e</span></p>
    <p className="nota">CO₂e reúne o impacto dos gases de efeito estufa em uma mesma medida: dióxido de carbono equivalente.</p>
    <p className="nota">Escopo {result.escopo}{result.escopo === '2' ? ' · Emissões indiretas associadas à energia adquirida.' : result.escopo === '1' ? ' · Emissões diretas das operações da empresa.' : ''}</p>
    <dl className="calculation-trail">
      <div><dt>01 · Quantidade original</dt><dd>{formatDecimal(result.quantidade_informada)} {result.unidade_informada}</dd></div>
      <div><dt>02 · Conversão registrada</dt><dd>{formatDecimal(result.quantidade_convertida)} {result.unidade_base}</dd></div>
      <div><dt>03 · Fator aplicado</dt><dd>{formatDecimal(result.fator_valor)} kgCO₂e/{result.unidade_base}</dd></div>
    </dl>
    {j.factorLoading && <p role="status" className="nota">Carregando referência do fator…</p>}
    <FormFeedback message={j.factorError} retry={j.retryFactor} retryLabel="Carregar referência novamente" disabled={j.factorLoading}/>
    <details className="factor-details"><summary>Rastreabilidade do cálculo · {result.fator_versao}</summary><dl>
      <dt>Fator / versão</dt><dd>{formatDecimal(result.fator_valor)} kgCO₂e/{result.unidade_base} · {result.fator_versao}</dd>
      <dt>Status e referência</dt><dd>{j.factor ? `${j.factor.status} — ${j.factor.fonte_referencia}` : j.factorLoading ? 'Carregando referência…' : 'Metadados do fator indisponíveis.'}</dd>
      <dt>Autor do lançamento</dt><dd>{result.criado_por_uid || 'Não registrado'}</dd>
      <dt>Data do lançamento</dt><dd><RecordedDate value={result.criado_em}/></dd>
      <dt>Última atualização por</dt><dd>{result.atualizado_por_uid || 'Não registrado'}</dd>
      <dt>Data da atualização</dt><dd><RecordedDate value={result.atualizado_em}/></dd>
    </dl></details>
    <p className="nota result-disclaimer">Estimativa limitada às fontes previstas. Fatores preliminares não representam inventário homologado.</p>
    <RevisionHistory key={`${result.id}-${j.historyVersion}`} id={result.id}/>
    <div className="auth-actions">
      <button className="btn ghost" disabled={j.busy} onClick={() => void j.checkOriginal()}>{j.operation === 'check' ? 'Conferindo…' : 'Conferir cálculo original'}</button>
      {result.status !== 'cancelado' && <>
        <button type="button" className="btn ghost" disabled={j.busy} onClick={() => { if (!j.changeConflict) j.clearChangeFeedback(); setChange('corrigir'); }}>Corrigir consumo</button>
        <button type="button" className="btn ghost" disabled={j.busy} onClick={() => { if (!j.changeConflict) j.clearChangeFeedback(); setChange('cancelar'); }}>Cancelar lançamento</button>
      </>}
    </div>
    {change && <ActionDialog title={change === 'corrigir' ? 'Corrigir consumo' : 'Cancelar lançamento?'} busy={j.busy} onClose={closeChange}>
      <form onChange={() => j.editConsumptionChange(change)} onSubmit={event => {
        event.preventDefault();
        void j.changeConsumption(change, new FormData(event.currentTarget), finishChange);
      }}>
        {change === 'cancelar' && <p>O cancelamento é irreversível. O lançamento deixa de compor novos snapshots e permanece no histórico.</p>}
        <fieldset className="journey-fields" disabled={j.busy || j.changeConflict}>
          {change === 'corrigir' && <div className="grid">
            <label>Quantidade corrigida<input name="quantidade" required inputMode="decimal" defaultValue={result.quantidade_informada}/></label>
            <label>Medida corrigida<select name="unidade_medida" required defaultValue={result.unidade_informada}>
              {[...new Set([result.unidade_informada, ...(j.factor?.unidades_aceitas ?? [])])].map(measure => <option key={measure}>{measure}</option>)}
            </select></label>
          </div>}
          <label>Motivo<textarea name="motivo" required maxLength={500}/></label>
          <button className="btn" type="submit">{j.busy ? 'Salvando…' : change === 'corrigir' ? 'Salvar correção' : 'Confirmar cancelamento'}</button>
        </fieldset>
        <FormFeedback message={j.changeError} focus retry={j.changeConflict ? () => void j.reloadConflict(finishChange) : undefined}
          retryLabel="Recarregar dados do lançamento" disabled={j.busy}/>
      </form>
    </ActionDialog>}
  </section>;
}
