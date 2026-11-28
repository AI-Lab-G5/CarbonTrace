import { useEffect, useRef } from 'react';

const LEVELS = 17;

/**
 * Campo escalar determinístico de isolinhas (Marching Squares) para a hero do CarbonTrace.
 * Renderiza curvas topográficas sólidas sem gradientes, com reação amortecida ao ponteiro,
 * modulação por rolagem, suporte a prefers-reduced-motion e pausa automática fora da viewport.
 */
export function CarbonTopography() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = canvas.getContext('2d');
    } catch {
      ctx = null;
    }
    if (!ctx) return;

    const motionQuery =
      typeof window.matchMedia === 'function'
        ? window.matchMedia('(prefers-reduced-motion: reduce)')
        : null;
    let reducedMotion = motionQuery?.matches ?? false;
    let isVisible = true;
    let isTabVisible = typeof document !== 'undefined' ? document.visibilityState !== 'hidden' : true;
    let rafId = 0;

    let width = 0;
    let height = 0;
    let cols = 0;
    let rows = 0;
    let grid = new Float32Array(0);

    const pointer = {
      targetX: 0.74,
      targetY: 0.3,
      x: 0.74,
      y: 0.3,
      strength: 0,
      targetStrength: 0,
    };

    let scrollPhase = 0;
    let elapsed = 0;
    let lastTs = 0;

    const sampleField = (nx: number, ny: number, t: number) => {
      const aspect = width / Math.max(1, height);

      // Dois cumes assimétricos + sela cartográfica concentrados no quadrante superior direito
      // e na metade direita, preservando leitura nítida sobre o texto editorial à esquerda.
      const x1 = (nx - 0.76) * aspect;
      const y1 = ny - 0.24;
      const peakPrimary = Math.exp(-(x1 * x1 * 1.15 + y1 * y1 * 2.15)) * 1.65;

      const x2 = (nx - 0.38) * aspect;
      const y2 = ny - 0.14;
      const peakSecondary = Math.exp(-(x2 * x2 * 1.5 + y2 * y2 * 2.8)) * 0.85;

      const x3 = (nx - 0.88) * aspect;
      const y3 = ny - 0.74;
      const peakLower = Math.exp(-(x3 * x3 * 1.4 + y3 * y3 * 1.9)) * 0.92;

      const sx = (nx - 0.56) * aspect;
      const sy = ny - 0.42;
      const driftA = Math.sin(sx * 2.75 + t * 0.28 + scrollPhase) * Math.cos(sy * 2.45 - t * 0.2);
      const driftB = Math.sin((sx * 1.65 - sy * 2.2) * 1.85 - t * 0.18) * 0.42;

      // Deformação local amortecida em resposta ao ponteiro
      const dx = (nx - pointer.x) * aspect;
      const dy = ny - pointer.y;
      const distSq = dx * dx + dy * dy;
      const pointerBump = pointer.strength * 0.68 * Math.exp(-distSq * 10.5);

      return driftA * 0.38 + driftB * 0.28 + peakPrimary + peakSecondary + peakLower + pointerBump;
    };

    const drawFrame = (t: number) => {
      if (!width || !height || !cols || !rows) return;
      ctx.clearRect(0, 0, width, height);

      const cellW = width / (cols - 1);
      const cellH = height / (rows - 1);

      for (let r = 0; r < rows; r++) {
        const ny = r / (rows - 1);
        const rowOffset = r * cols;
        for (let c = 0; c < cols; c++) {
          const nx = c / (cols - 1);
          grid[rowOffset + c] = sampleField(nx, ny, t);
        }
      }

      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';

      // Marching Squares sem alocações por célula para manter 60fps constantes sem GC churn
      for (let lvl = 0; lvl < LEVELS; lvl++) {
        const threshold = -0.62 + (lvl / (LEVELS - 1)) * 2.55;
        const isIndexContour = lvl % 4 === 2;
        const isRidgeContour = lvl >= LEVELS - 4;

        ctx.beginPath();
        if (isRidgeContour && isIndexContour) {
          ctx.strokeStyle = 'rgba(0, 229, 153, 0.50)';
          ctx.lineWidth = 1.35;
        } else if (isRidgeContour) {
          ctx.strokeStyle = 'rgba(0, 229, 153, 0.28)';
          ctx.lineWidth = 1.05;
        } else if (isIndexContour) {
          ctx.strokeStyle = 'rgba(0, 229, 153, 0.24)';
          ctx.lineWidth = 1.1;
        } else {
          ctx.strokeStyle = 'rgba(46, 108, 76, 0.44)';
          ctx.lineWidth = 0.9;
        }

        for (let r = 0; r < rows - 1; r++) {
          const y0 = r * cellH;
          const y1 = y0 + cellH;
          const row0 = r * cols;
          const row1 = row0 + cols;

          for (let c = 0; c < cols - 1; c++) {
            const v0 = grid[row0 + c];
            const v1 = grid[row0 + c + 1];
            const v2 = grid[row1 + c + 1];
            const v3 = grid[row1 + c];

            const state =
              (v0 >= threshold ? 8 : 0) |
              (v1 >= threshold ? 4 : 0) |
              (v2 >= threshold ? 2 : 0) |
              (v3 >= threshold ? 1 : 0);

            if (state === 0 || state === 15) continue;

            const x0 = c * cellW;
            const x1 = x0 + cellW;

            const dTop = v1 - v0;
            const tx = x0 + (Math.abs(dTop) < 1e-5 ? 0.5 : (threshold - v0) / dTop) * cellW;
            const dRight = v2 - v1;
            const ry = y0 + (Math.abs(dRight) < 1e-5 ? 0.5 : (threshold - v1) / dRight) * cellH;
            const dBottom = v2 - v3;
            const btx = x0 + (Math.abs(dBottom) < 1e-5 ? 0.5 : (threshold - v3) / dBottom) * cellW;
            const dLeft = v3 - v0;
            const ly = y0 + (Math.abs(dLeft) < 1e-5 ? 0.5 : (threshold - v0) / dLeft) * cellH;

            switch (state) {
              case 1:
              case 14:
                ctx.moveTo(x0, ly); ctx.lineTo(btx, y1);
                break;
              case 2:
              case 13:
                ctx.moveTo(btx, y1); ctx.lineTo(x1, ry);
                break;
              case 3:
              case 12:
                ctx.moveTo(x0, ly); ctx.lineTo(x1, ry);
                break;
              case 4:
              case 11:
                ctx.moveTo(tx, y0); ctx.lineTo(x1, ry);
                break;
              case 5:
                ctx.moveTo(x0, ly); ctx.lineTo(tx, y0);
                ctx.moveTo(btx, y1); ctx.lineTo(x1, ry);
                break;
              case 6:
              case 9:
                ctx.moveTo(tx, y0); ctx.lineTo(btx, y1);
                break;
              case 7:
              case 8:
                ctx.moveTo(x0, ly); ctx.lineTo(tx, y0);
                break;
              case 10:
                ctx.moveTo(tx, y0); ctx.lineTo(x1, ry);
                ctx.moveTo(x0, ly); ctx.lineTo(btx, y1);
                break;
            }
          }
        }
        ctx.stroke();
      }

      // Retículo de precisão apenas quando o ponteiro está ativo
      if (pointer.strength > 0.04 && !reducedMotion) {
        const px = pointer.x * width;
        const py = pointer.y * height;
        const arm = 7;
        ctx.beginPath();
        ctx.strokeStyle = `rgba(0, 229, 153, ${(pointer.strength * 0.45).toFixed(3)})`;
        ctx.lineWidth = 1;
        ctx.moveTo(px - arm, py);
        ctx.lineTo(px + arm, py);
        ctx.moveTo(px, py - arm);
        ctx.lineTo(px, py + arm);
        ctx.stroke();
      }
    };

    const shouldAnimate = () => !reducedMotion && isVisible && isTabVisible;

    const tick = (ts: number) => {
      if (!lastTs) lastTs = ts;
      const dt = Math.min((ts - lastTs) / 1000, 0.05);
      lastTs = ts;

      elapsed += dt;

      const smooth = 1 - Math.exp(-dt * 6.5);
      pointer.x += (pointer.targetX - pointer.x) * smooth;
      pointer.y += (pointer.targetY - pointer.y) * smooth;
      pointer.strength += (pointer.targetStrength - pointer.strength) * smooth;

      drawFrame(elapsed);

      if (shouldAnimate()) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        rafId = 0;
      }
    };

    const syncLoop = (forceRedraw = false) => {
      if (rafId) {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
      }
      lastTs = 0;
      if (shouldAnimate()) {
        rafId = window.requestAnimationFrame(tick);
      } else if (forceRedraw) {
        drawFrame(elapsed);
      }
    };

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = Math.max(1, Math.floor(rect.width));
      height = Math.max(1, Math.floor(rect.height));
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const step = width < 640 ? 22 : width < 1050 ? 20 : 18;
      cols = Math.max(12, Math.ceil(width / step) + 1);
      rows = Math.max(10, Math.ceil(height / step) + 1);
      grid = new Float32Array(cols * rows);

      // Redesenha imediatamente mesmo pausado ou em movimento reduzido para nunca ficar em branco
      drawFrame(elapsed);
    };

    resize();
    syncLoop(false);

    const host = canvas.parentElement;

    const onPointerMove = (event: PointerEvent) => {
      if (reducedMotion) return;
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      pointer.targetX = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
      pointer.targetY = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
      pointer.targetStrength = 1;
    };

    const onPointerLeave = () => {
      pointer.targetStrength = 0;
    };

    const onScroll = () => {
      if (reducedMotion || !isVisible || !isTabVisible) return;
      scrollPhase = (window.scrollY || 0) * 0.0014;
    };

    const onVisibilityChange = () => {
      isTabVisible = document.visibilityState !== 'hidden';
      syncLoop(false);
    };

    const onMotionChange = (event: MediaQueryListEvent) => {
      reducedMotion = event.matches;
      syncLoop(true);
    };

    host?.addEventListener('pointermove', onPointerMove, { passive: true });
    host?.addEventListener('pointerleave', onPointerLeave, { passive: true });
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', resize, { passive: true });
    document.addEventListener('visibilitychange', onVisibilityChange);
    motionQuery?.addEventListener?.('change', onMotionChange);

    let observer: IntersectionObserver | null = null;
    if (typeof IntersectionObserver !== 'undefined') {
      observer = new IntersectionObserver(
        entries => {
          const entry = entries[0];
          isVisible = Boolean(entry?.isIntersecting);
          syncLoop(false);
        },
        { threshold: 0.02 }
      );
      observer.observe(canvas);
    }

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      host?.removeEventListener('pointermove', onPointerMove);
      host?.removeEventListener('pointerleave', onPointerLeave);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', resize);
      document.removeEventListener('visibilitychange', onVisibilityChange);
      motionQuery?.removeEventListener?.('change', onMotionChange);
      observer?.disconnect();
    };
  }, []);

  return (
    <div className="hero-topography" aria-hidden="true">
      <canvas ref={canvasRef} className="hero-topography-canvas" />
    </div>
  );
}
