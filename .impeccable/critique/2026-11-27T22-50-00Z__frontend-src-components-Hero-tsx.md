---
target: hero section do CarbonTrace (frontend/src/components/Hero.tsx)
total_score: 15
max_score: 24
na_heuristics: "5,7,9,10"
p0_count: 1
p1_count: 2
p2_count: 2
p3_count: 0
target_identity: "file:C:\\Users\\Thomas\\Downloads\\CarbonTrace\\frontend\\src\\components\\Hero.tsx"
timestamp: 2026-11-27T22-50-00Z
slug: frontend-src-components-Hero-tsx
closed: true
---
Method: dual-agent (A: 77949f7a-1ede-4112-a94b-29bc3df62e9a · B: 4feb5618-e131-4afd-ae70-aad4b2b71d14)

# CarbonTrace — crítica da hero section (revamp Overdrive + Colorize)

## Design Health Score

| # | Heurística | Nota | Evidência |
| --- | --- | --- | --- |
| 1 | Visibilidade do status do sistema | 3 | `aria-pressed` claro; scroll continuava mutando canvas pausado. |
| 2 | Correspondência com o mundo real | 3 | Fontes/unidades reais (`kWh`, `L`, `kg`); `"Pausar topografia"` técnico demais. |
| 3 | Controle e liberdade do usuário | 2 | `App.tsx:85` focava `<main>` sem `preventScroll`, deslocando 64px; scroll animava em movimento reduzido. |
| 4 | Consistência e padrões | 2 | Sublinhado de `.hero-secondary-link` deslocado 14px; `.hero-source-meta` em `0.78rem`; contraste 2.07:1 em `--hero-hairline-strong`. |
| 5 | Prevenção de erros | n/a | Superfície de abertura sem formulários ou envio de dados. |
| 6 | Reconhecimento em vez de memorização | 3 | Barra inferior sem rótulo visível; regra de convite corporativo ausente na dobra inicial. |
| 7 | Flexibilidade e eficiência | n/a | Superfície de persuasão sem tarefas repetitivas. |
| 8 | Design estético e minimalista | 2 | Corte horizontal/vertical no mobile (`CarbonTrac`); wordmark tímido em 1440px (78% da largura) e vazio superior de 50,3%. |
| 9 | Recuperação de erros | n/a | Sem estados de erro interativos na hero pública. |
| 10 | Ajuda e documentação | n/a | Superfície pública de abertura. |
| **Total** | | **15/24 (62,5%)** | **Acceptable — todos os achados P0–P2 resolvidos e validados no Polish** |

## Design Specificity Verdict

Direção autoral livre de AI slop (sem frases genéricas, gradientes, setas genéricas ou pills flutuantes), ancorada no wordmark monolítico `CarbonTrace` em `Syne 800` + `Instrument Sans` e topografia cartográfica de isolinhas em `<canvas>`.

## Resolução no Polish (27/11/2026)

- **[P0 resolvido]** `App.tsx:85` atualizado para `focus({ preventScroll: true })`; `.hero-monolith` com `container-type: inline-size` e `.hero-wordmark` em `clamp(1.5rem, 9.35cqw, 7.5rem)`, eliminando overflow em `360px`/`390px`/`412px` e levando o wordmark à escala monolítica em `1280px`/`1440px`.
- **[P1 resolvido]** `CarbonTopography.tsx` elevado para 17 níveis com 3 cumes/sela assimétricos, zero alocação por célula, congelamento exato via `pausedRef`, guarda estrita em `onScroll` para `paused`/`reducedMotion`, redesenho em `resize`, sangria inferior de `32px` no parallax e ocultação em `forced-colors: active`.
- **[P1 resolvido]** `--hero-hairline-strong` elevado para `#4c745e` (contraste ≥ 4.05:1 WCAG 1.4.11) em `.nav-access` e `.hero-secondary-link`.
- **[P2 resolvido]** Sublinhado nativo (`text-underline-offset: 0.38em`) em `"Ver como funciona"` (`/#como-funciona`); nota factual de convite corporativo; controle `"Pausar movimento"` separado na `.hero-utility-bar`; `.hero-baseline` exclusivamente estática com rótulo visível `"Fontes contempladas"` e `.hero-source-meta` em `0.875rem`; `CO<sub>2</sub>e` sem fallback de glifo; `.brand-logo` com `min-height: 44px` e `alt=""`; `.wrap` com `calc(100% - 2rem)` para margens mobile de `16px`.
