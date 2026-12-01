import { useEffect, useRef, useState } from 'react';
import type { User } from 'firebase/auth';
import { API_BASE_URL, API_READ_TIMEOUT } from '@/apiConfig';
import { StatusIcon } from '@/components/StatusIcon';
import { FormFeedback } from '@/components/FormFeedback';

type Format = 'csv' | 'pdf';
const mediaTypes = { csv: 'text/csv', pdf: 'application/pdf' };

export function SnapshotExports({ id, user, expired }: { id: string; user: User; expired: () => void }) {
  const request = useRef<AbortController | null>(null);
  const [working, setWorking] = useState<Format | null>(null);
  const [failed, setFailed] = useState<Format | null>(null);
  const [downloaded, setDownloaded] = useState<Format | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function download(format: Format) {
    if (request.current) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(API_READ_TIMEOUT)]);
    request.current = controller;
    setWorking(format);
    setFailed(null);
    setDownloaded(null);
    const type = mediaTypes[format];
    try {
      const token = await user.getIdToken();
      const response = await fetch(`${API_BASE_URL}/v1/snapshots/${encodeURIComponent(id)}/exportar.${format}`, {
        headers: { Authorization: `Bearer ${token}`, Accept: type },
        signal,
      });
      if (controller.signal.aborted) return;
      if (response.status === 401) { expired(); return; }
      if (!response.ok || response.headers.get('content-type')?.split(';')[0].trim() !== type) {
        throw new Error('Arquivo indisponível');
      }
      const file = await response.blob();
      if (controller.signal.aborted) return;
      if (!file.size) throw new Error('Arquivo vazio');
      const url = URL.createObjectURL(file);
      const link = document.createElement('a');
      link.href = url;
      link.download = `carbontrace-${id}.${format}`;
      document.body.append(link);
      try { link.click(); }
      finally {
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
      setDownloaded(format);
    } catch {
      if (!controller.signal.aborted) setFailed(format);
    } finally {
      if (!controller.signal.aborted) {
        setWorking(null);
        request.current = null;
      }
    }
  }
  return <section aria-label="Exportação do snapshot">
    <div className="auth-actions">
      <button type="button" className="btn ghost" disabled={Boolean(working)} onClick={() => void download('csv')}>Exportar CSV</button>
      <button type="button" className="btn ghost" disabled={Boolean(working)} onClick={() => void download('pdf')}>Exportar PDF</button>
    </div>
    <div role="status">
      {working && <p><span className="spinner small-spinner" aria-hidden="true"/> Preparando {working.toUpperCase()}…</p>}
      {downloaded && <p><StatusIcon kind="success"/>Download de {downloaded.toUpperCase()} iniciado.</p>}
    </div>
    <FormFeedback message={failed ? `Não foi possível exportar ${failed.toUpperCase()}. Tente novamente.` : ''}
      retry={failed ? () => void download(failed) : undefined}/>
  </section>;
}
