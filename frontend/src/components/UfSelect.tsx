import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { ufOptions } from '@/utils/ufs';

function normalize(text: string) {
  return text.trim().normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
}

function filterOptions(query: string) {
  const term = normalize(query);
  if (!term) return ufOptions;
  const exactCode = ufOptions.find(([code]) => code.toLowerCase() === term);
  return exactCode ? [exactCode] : ufOptions.filter(([code, name]) =>
    code.toLowerCase().startsWith(term) || normalize(name).includes(term),
  );
}

interface UfSelectProps {
  value: string;
  onChange: (value: string) => void;
  error?: string;
}

export function UfSelect({ value, onChange, error }: UfSelectProps) {
  const [query, setQuery] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState(-1);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const open = query !== null;
  const options = filterOptions(query ?? '');
  const activeCode = open ? options[activeIndex]?.[0] : undefined;

  useEffect(() => {
    const scroll = list.current;
    const option = scroll?.children[activeIndex];
    if (!activeCode || !scroll || !(option instanceof HTMLElement)) return;
    const top = option.offsetTop;
    const bottom = top + option.offsetHeight;
    if (top < scroll.scrollTop) scroll.scrollTop = top;
    if (bottom > scroll.scrollTop + scroll.clientHeight) scroll.scrollTop = bottom - scroll.clientHeight;
  }, [activeCode, activeIndex]);

  function openList() {
    setQuery('');
    setActiveIndex(-1);
  }

  function closeList() {
    setQuery(null);
    setActiveIndex(-1);
  }

  function choose(code: string) {
    onChange(code);
    input.current?.focus();
    closeList();
  }

  function handleKey(event: KeyboardEvent<HTMLInputElement>) {
    if (event.nativeEvent.isComposing) return;
    switch (event.key) {
      case 'ArrowDown':
      case 'ArrowUp': {
        event.preventDefault();
        if (!open) openList();
        if (!options.length) return;
        const direction = event.key === 'ArrowDown' ? 1 : -1;
        const start = activeIndex < 0 && direction < 0 ? 0 : activeIndex;
        setActiveIndex((start + direction + options.length) % options.length);
        break;
      }
      case 'Enter':
        if (!open) return;
        event.preventDefault();
        if (activeCode) choose(activeCode);
        else if (options.length) closeList();
        break;
      case 'Escape':
        if (!open) return;
        event.preventDefault();
        closeList();
        break;
    }
  }

  return <div className="form-field">
    <label htmlFor="unit-uf">UF</label>
    <div className="uf-select" onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) closeList();
    }}>
      <input type="hidden" name="uf" value={value}/>
      <input id="unit-uf" ref={input} role="combobox" value={query ?? value}
        placeholder={open ? 'Sigla ou nome' : 'Selecione a UF'}
        autoComplete="off" autoCorrect="off" spellCheck={false}
        aria-autocomplete="list" aria-expanded={open} aria-controls="unit-uf-options"
        aria-activedescendant={activeCode ? `unit-uf-option-${activeCode}` : undefined}
        aria-required="true" aria-invalid={Boolean(error) || undefined}
        aria-describedby={error ? 'unit-uf-error' : undefined}
        onFocus={openList} onClick={() => { if (!open) openList(); }}
        onChange={event => {
          setQuery(event.target.value);
          setActiveIndex(event.target.value.trim() ? 0 : -1);
          if (list.current) list.current.scrollTop = 0;
        }}
        onKeyDown={handleKey}/>
      <button type="button" className="uf-select-toggle" tabIndex={-1}
        aria-label={open ? 'Fechar lista de UFs' : 'Abrir lista de UFs'}
        aria-controls="unit-uf-options" aria-expanded={open}
        onMouseDown={event => event.preventDefault()}
        onClick={() => {
          if (open) closeList();
          else { input.current?.focus(); openList(); }
        }}/>
      <div className="uf-select-menu" hidden={!open}>
        <ul id="unit-uf-options" role="listbox" aria-label="Unidades federativas" ref={list}>
          {open && options.map(([code, name]) => <li key={code} id={`unit-uf-option-${code}`}
            role="option" aria-selected={code === value} data-active={activeCode === code || undefined}
            onMouseDown={event => event.preventDefault()} onClick={() => choose(code)}>
            <span>{code}</span><span>{name}</span>
          </li>)}
        </ul>
        {open && !options.length && <p role="status">Nenhuma UF encontrada. Tente outra busca.</p>}
      </div>
    </div>
    {error && <small className="field-error" id="unit-uf-error">{error}</small>}
  </div>;
}
