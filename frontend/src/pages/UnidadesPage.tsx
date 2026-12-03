import { useRef, useState } from 'react';
import { FONTES_APROVADAS, type Unidade } from '@/types/api';
import { sourceName } from '@/utils/presentation';
import { useNavigate } from 'react-router';
import { useJornadasContext } from '@/hooks/useJornadasContext';
import { LoadingCards } from '@/components/LoadingCards';
import { ActionDialog } from '@/components/ActionDialog';
import { StatusIcon } from '@/components/StatusIcon';
import { FormFeedback } from '@/components/FormFeedback';
import { UfSelect } from '@/components/UfSelect';

export function UnidadesPage() {
  const j = useJornadasContext();
  const navigate = useNavigate();
  const [editing, setEditing] = useState<Unidade>();
  const [editingUf, setEditingUf] = useState('');
  const [deactivating, setDeactivating] = useState<Unidade>();
  const formHeading = useRef<HTMLHeadingElement>(null);
  function startEditing(unit: Unidade) {
    j.beginUnitForm();
    setEditing(unit);
    setEditingUf(unit.uf);
    formHeading.current?.focus();
  }
  return <>
    <section aria-label="Unidades cadastradas" className="units-section">
      <div className="section-heading"><h2>Suas lojas</h2><span className="count-badge">{j.units.length} carregadas</span></div>
      <FormFeedback message={j.unitsError} retry={j.retryUnits} retryLabel="Consultar novamente"/>
      {j.unitsLoading ? <LoadingCards label="Carregando unidades…"/> : !j.units.length && !j.unitsError ? <div className="empty-state"><span className="empty-symbol" aria-hidden="true">⌂</span><h3>Comece pela primeira loja</h3><p>Nenhuma unidade encontrada. Cadastre sua primeira loja.</p><a className="text-link" href="#cadastro-unidade">Cadastrar unidade ↓</a></div> : <ul className="unit-grid">
        {j.units.map(u => <li key={u.id} className={`unit-card ${j.createdId === u.id ? 'just-created' : ''}`}>
          <span className="unit-symbol" aria-hidden="true">⌂</span>
          <h3 id={`unit-heading-${u.id}`} tabIndex={-1}>{u.nome}</h3><p>{u.cidade} / {u.uf}{u.codigo ? ` · ${u.codigo}` : ''}</p>
          {u.ativa === false && <p><StatusIcon kind="inactive"/>Unidade desativada</p>}
          {j.createdId === u.id && <span className="new-label">Recém-cadastrada</span>}
          <div className="unit-actions"><button className="text-link" disabled={j.busy} onClick={() => void j.consultUnit(u.id)}>{j.operation === `unit-${u.id}` ? 'Consultando…' : 'Consultar loja'}</button>
          <button className="text-link" disabled={j.busy} onClick={() => startEditing(u)}>Editar unidade</button>
          {u.ativa !== false && <button className="text-link" disabled={j.busy} onClick={() => {
            j.clearDeactivationError();
            setDeactivating(u);
          }}>Desativar unidade</button>}
          {u.ativa !== false && <button className="btn ghost" disabled={j.busy} onClick={() => { if (j.unit !== u.id) j.selectUnit(u.id); navigate('/consumos'); }}>Registrar consumo →</button>}</div>
        </li>)}
      </ul>}
      {j.cursor && <button className="btn ghost" disabled={j.busy} onClick={() => void j.moreUnits()}>{j.operation === 'more-units' ? 'Carregando…' : 'Mais unidades'}</button>}
      {j.selectedUnit && <div className="unit-detail feedback" role="region" aria-label="Detalhes da loja"><strong>{j.selectedUnit.nome}</strong><p>{j.selectedUnit.cidade} / {j.selectedUnit.uf}</p></div>}
    </section>
    <section className="card" id="cadastro-unidade" aria-labelledby="unit-form-heading">
      <h2 id="unit-form-heading" ref={formHeading} tabIndex={-1}>{editing ? 'Editar unidade' : 'Cadastrar unidade'}</h2>
      {editing?.codigo && <p>Código da unidade: {editing.codigo}</p>}
      <form key={editing?.id ?? 'create'} onSubmit={event => {
        event.preventDefault();
        void j.saveUnit(new FormData(event.currentTarget), editing);
      }}>
        <fieldset disabled={j.busy || j.unitsLoading || Boolean(j.unitsError)} className="journey-fields">
          <div className="grid">
            {(['nome', 'cidade', 'uf', 'codigo'] as const).filter(name => !editing || name !== 'codigo').map(name => {
              if (name === 'uf') return <UfSelect key={name} value={editing ? editingUf : j.unitDraft.uf}
                error={j.invalidFields.uf} onChange={uf => {
                  if (editing) { setEditingUf(uf); j.clearFieldError('uf'); }
                  else j.updateUnitDraft('uf', uf);
                }}/>;
              const labels = { nome: 'Nome', cidade: 'Cidade', codigo: 'Código da unidade' };
              const inputValue = editing ? { defaultValue: editing[name] ?? '' } : { value: j.unitDraft[name] };
              return <div className="form-field" key={name}>
                <label htmlFor={`unit-${name}`}>{labels[name]}</label>
                <input id={`unit-${name}`} name={name} required
                  maxLength={name === 'codigo' ? 40 : 120}
                  placeholder={name === 'codigo' ? 'Ex.: sp-001' : undefined}
                  {...inputValue}
                  onChange={event => {
                    if (editing) j.clearFieldError(name);
                    else j.updateUnitDraft(name, event.target.value);
                  }}
                  aria-invalid={Boolean(j.invalidFields[name]) || undefined}
                  aria-describedby={j.invalidFields[name] ? `unit-${name}-error` : undefined}/>
                {j.invalidFields[name] && <small className="field-error" id={`unit-${name}-error`}>{j.invalidFields[name]}</small>}
              </div>;
            })}
          </div>
          <fieldset className="journey-fields">
            <legend>Fontes esperadas</legend>
            <p className="nota">Sem seleção, a unidade aceita qualquer fonte do catálogo.</p>
            <div className="unit-checkboxes">
              {FONTES_APROVADAS.map(sourceId => <label key={sourceId}>
                <input type="checkbox" name="fontes_esperadas" value={sourceId}
                  {...(editing ? { defaultChecked: editing.fontes_esperadas?.includes(sourceId) } : {
                    checked: j.unitDraft.fontes.split(',').includes(sourceId),
                    onChange: event => {
                      const selected = j.unitDraft.fontes.split(',').filter(Boolean);
                      j.updateUnitDraft('fontes', (event.target.checked
                        ? [...selected, sourceId] : selected.filter(item => item !== sourceId)).join(','));
                    },
                  })}/>
                {sourceName(sourceId)}
              </label>)}
            </div>
          </fieldset>
          {editing?.ativa === false && <div className="unit-checkboxes">
            <label><input type="checkbox" name="ativa" />Reativar unidade</label>
          </div>}
          <FormFeedback key={j.attempt} message={j.unitFormError} focus/>
          <div className="auth-actions">
            <button className="btn">{j.operation === 'unit' ? 'Salvando…' : editing ? 'Salvar alterações' : 'Cadastrar'}</button>
            {editing && <button type="button" className="btn ghost" onClick={() => { setEditing(undefined); j.beginUnitForm(); }}>Voltar ao cadastro</button>}
          </div>
        </fieldset>
      </form>
    </section>
    {deactivating && <ActionDialog title={`Desativar ${deactivating.nome}?`} busy={j.busy} onClose={() => setDeactivating(undefined)}>
      <p>A unidade deixará de aceitar novos lançamentos. O histórico permanece disponível.</p>
      <FormFeedback message={j.deactivationError} focus/>
      <button className="btn" disabled={j.busy} onClick={() => void j.deactivateUnit(deactivating, () => {
        if (editing?.id === deactivating.id) setEditing(undefined);
        setDeactivating(undefined);
        requestAnimationFrame(() => document.getElementById(`unit-heading-${deactivating.id}`)?.focus());
      })}>{j.busy ? 'Desativando…' : 'Confirmar desativação'}</button>
    </ActionDialog>}
  </>;
}
