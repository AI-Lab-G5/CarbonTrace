import { useEffect, useId, useRef, type ReactNode } from 'react';

export function ActionDialog({ title, busy, onClose, children }: {
  title: string; busy: boolean; onClose: () => void; children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const dismiss = useRef<HTMLButtonElement>(null);
  const headingId = useId();

  useEffect(() => {
    const element = dialog.current!;
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    element.showModal();
    dismiss.current?.focus();
    return () => {
      if (element.open) element.close();
      if (trigger?.isConnected) trigger.focus();
    };
  }, []);

  const close = () => dialog.current?.close();
  return <dialog ref={dialog} className="card action-dialog" aria-labelledby={headingId}
    onCancel={event => { if (busy) event.preventDefault(); }}
    onClose={() => { if (!dialog.current?.open) onClose(); }}>
    <h2 id={headingId}>{title}</h2>
    {children}
    <button ref={dismiss} className="btn ghost" type="button" disabled={busy} onClick={close}>Voltar</button>
  </dialog>;
}
