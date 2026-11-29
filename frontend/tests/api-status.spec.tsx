import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';
import { ApiStatus } from '../src/components/ApiStatus';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

function respostaSaudavel() {
  return new Response(JSON.stringify({
    status: 'ok',
    servico: 'carbontrace-api',
    emulador: false,
  }));
}

function respostaPronta() {
  return new Response(JSON.stringify({ status: 'pronto' }));
}

test('mostra carregamento após 10 segundos e recupera aos 40 segundos', async () => {
  vi.useFakeTimers();

  const fetcher = vi.fn()
    .mockImplementationOnce((_url: string, options: RequestInit) =>
      new Promise<Response>((resolve, reject) => {
        const timer = setTimeout(() => resolve(respostaSaudavel()), 40_000);

        options.signal?.addEventListener('abort', () => {
          clearTimeout(timer);
          reject(new DOMException('cancelado', 'AbortError'));
        }, { once: true });
      })
    )
    .mockResolvedValueOnce(respostaPronta());

  vi.stubGlobal('fetch', fetcher);
  const { unmount } = render(<ApiStatus apiBaseUrl="https://api.example.test" />);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(10_000);
  });

  expect(screen.getByText(/primeira conexão pode levar/i)).toBeVisible();
  expect(screen.queryByText(/Erro de conexão:/i)).not.toBeInTheDocument();

  await act(async () => {
    await vi.advanceTimersByTimeAsync(30_000);
  });

  expect(screen.getByText('Pronta')).toBeVisible();
  expect(fetcher).toHaveBeenCalledTimes(2);
  expect(fetcher.mock.calls[1][0]).toBe('https://api.example.test/readyz');

  unmount();
});

test('encerra a espera em 90 segundos e permite tentar novamente', async () => {
  vi.useFakeTimers();

  const fetcher = vi.fn((_url: string, options: RequestInit) =>
    new Promise<Response>((_resolve, reject) => {
      options.signal?.addEventListener('abort', () => {
        reject(new DOMException('cancelado', 'AbortError'));
      }, { once: true });
    })
  );

  vi.stubGlobal('fetch', fetcher);
  const { unmount } = render(<ApiStatus apiBaseUrl="https://api.example.test" />);

  await act(async () => {
    await vi.advanceTimersByTimeAsync(89_999);
  });

  expect(screen.getByText(/◌ Carregando/)).toBeVisible();
  expect(screen.queryByText(/Erro de conexão:/i)).not.toBeInTheDocument();

  await act(async () => {
    await vi.advanceTimersByTimeAsync(1);
  });

  expect(screen.getByText(/A API demorou para responder/)).toBeVisible();
  expect(fetcher).toHaveBeenCalledTimes(1);

  fetcher
    .mockResolvedValueOnce(respostaSaudavel())
    .mockResolvedValueOnce(respostaPronta());

  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Tentar novamente' }));
  });

  expect(screen.getByText('Pronta')).toBeVisible();
  expect(fetcher).toHaveBeenCalledTimes(3);

  unmount();
});
