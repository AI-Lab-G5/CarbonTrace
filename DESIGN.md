---
name: CarbonTrace
description: Inventário de emissões em CO₂e para redes de varejo e franquias — arquitetura editorial escura em preto mineral e verde sólido.
colors:
  accent: "#00e599"
  accent-dark: "#00b377"
  accent-hover: "#33ecad"
  bg: "#000000"
  bg-soft: "#0e0e0e"
  card: "#141414"
  line: "#262626"
  control-border: "#626f66"
  control-border-hover: "#84968b"
  text: "#f3f4f6"
  muted: "#9ca3af"
  landing-text-muted: "#9eafa4"
  landing-caption: "#8d9b92"
  landing-border: "#243329"
  hero-surface: "#040705"
  hero-surface-elevated: "#0a120d"
  hero-hairline: "#1a2d22"
  hero-hairline-strong: "#4c745e"
  hero-ink: "#f2f6f3"
  hero-ink-secondary: "#a7bab0"
  hero-ink-muted: "#849a8e"
  hero-cta-ink: "#03100a"
  selected-bg: "#0b2119"
  selected-border: "#174d3b"
  institution-bg: "#0d1510"
  institution-border: "#26382d"
  topbar-bg: "rgba(0, 0, 0, 0.88)"
  status-loading: "#60a5fa"
  status-loading-bg: "#0f172a"
  status-loading-border: "#1e3a8a"
  status-success: "#00e599"
  status-success-bg: "#052e16"
  status-success-border: "#047857"
  status-error: "#f87171"
  status-error-bg: "#450a0a"
  status-error-border: "#991b1b"
  google-bg: "#131314"
  google-text: "#e3e3e3"
  google-border: "#8e918f"
  google-hover: "#232325"
typography:
  hero-wordmark:
    fontFamily: "'Orbitron', 'Instrument Sans', system-ui, sans-serif"
    fontSize: "clamp(1.35rem, 9.75cqw, 7.65rem)"
    fontWeight: 650
    lineHeight: 0.96
    letterSpacing: "0.045em"
    textTransform: "uppercase"
  hero-lead:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "clamp(1.18rem, 1.8vw, 1.48rem)"
    fontWeight: 500
    lineHeight: 1.35
    letterSpacing: "-0.018em"
  headline-max:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "3.2rem"
    fontWeight: 650
    lineHeight: 1.12
    letterSpacing: "-0.035em"
  workspace-title-max:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "2.3rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.03em"
  body:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  body-copy:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.65
  field-label:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "0.88rem"
    fontWeight: 500
    lineHeight: 1.55
  action:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 700
  landing-action:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 600
    lineHeight: 1.55
  eyebrow:
    fontFamily: "'Instrument Sans', \"Segoe UI\", system-ui, -apple-system, Roboto, Arial, sans-serif"
    fontSize: "0.7rem"
    fontWeight: 700
    letterSpacing: "0.12em"
  source-meta:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
  google-action:
    fontFamily: '"Google Sans Button", Arial, sans-serif'
    fontSize: "14px"
    fontWeight: 500
    lineHeight: "20px"
rounded:
  nav-action: "6px"
  landing-action: "6px"
  field: "10px"
  navigation: "12px"
  card: "14px"
  access-panel: "20px"
  pill: "999px"
  badge: "9999px"
spacing:
  micro: "0.25rem"
  compact: "0.5rem"
  small: "0.75rem"
  base: "1rem"
  medium: "1.25rem"
  large: "1.5rem"
  card: "1.75rem"
  group: "2rem"
  workspace-gap: "2.5rem"
  section-mobile: "3.5rem"
  section-desktop: "6rem"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.bg}"
    typography: "{typography.action}"
    rounded: "{rounded.pill}"
    padding: "0.78rem 1.5rem"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
    textColor: "{colors.bg}"
    rounded: "{rounded.pill}"
    padding: "0.78rem 1.5rem"
  button-landing:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.hero-cta-ink}"
    typography: "{typography.landing-action}"
    rounded: "{rounded.landing-action}"
    padding: "0.85rem 1.75rem"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.action}"
    rounded: "{rounded.pill}"
    padding: "0.78rem 1.5rem"
  button-google:
    backgroundColor: "{colors.google-bg}"
    textColor: "{colors.google-text}"
    typography: "{typography.google-action}"
    rounded: "{rounded.pill}"
    padding: "10px 12px"
  input:
    backgroundColor: "{colors.bg-soft}"
    textColor: "{colors.text}"
    rounded: "{rounded.field}"
    padding: "0.7rem 0.8rem"
  card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.text}"
    rounded: "{rounded.card}"
    padding: "{spacing.card}"
  nav-selected:
    backgroundColor: "{colors.selected-bg}"
    textColor: "{colors.accent}"
    rounded: "{rounded.navigation}"
    padding: "0.9rem 1rem"
  badge-success:
    backgroundColor: "{colors.status-success-bg}"
    textColor: "{colors.status-success}"
    rounded: "{rounded.badge}"
    padding: "0.25rem 0.625rem"
---

# Design System: CarbonTrace

## Overview

**Direção Editorial: Precisão Monolítica em Preto Mineral e Verde Sólido**

O CarbonTrace é uma plataforma de inventário de emissões de gases de efeito estufa (CO₂e) para redes de varejo e franquias. A apresentação pública foi reformulada em 27/11/2026 (ciclo `/impeccable overdrive → colorize → critique → polish`) para abandonar frases genéricas de marketing, gradientes decorativos, setas genéricas (`↗`, `↓`) e a antiga esfera verde com folha e etiquetas flutuantes.

Na nova hero section (`frontend/src/components/Hero.tsx`), o próprio nome **CarbonTrace** assume o protagonismo absoluto em tipografia display monolítica geométrica/cinética em caixa alta (`Orbitron 650`), apoiado por um campo cartográfico de curvas de nível (`CarbonTopography.tsx`, Marching Squares em HTML5 Canvas 2D), declaração direta do produto e índice estrutural estático das quatro fontes reais contempladas (`Eletricidade`, `Diesel`, `Gasolina`, `GLP`).

As telas autenticadas preservam a mesma identidade em preto e verde com maior densidade operacional para gestão de unidades, registro de consumos e rastreabilidade de fatores. Fotografias, nomes e links da equipe preservam a dimensão humana; UnB e AI Lab UnB identificam a origem acadêmica no rodapé escuro; o Google mantém sua identidade própria no controle de acesso.

**Key Characteristics:**

- Base escura em preto e preto mineral (`#040705`) com verde sólido de marca (`#00e599`) reservado ao destaque nominal (`Trace`), ação primária, foco e curvas-índice da topografia.
- Tipografia auto-hospedada: `Orbitron` (peso variável `400–900`, usada em `650` caixa alta) exclusiva para o wordmark monolítico da hero e `Instrument Sans` (pesos `400–700`) para interface, títulos editoriais e corpo, com algarismos tabulares em metadados e valores.
- Ausência total de gradientes decorativos, halos neon, frases-clichê, eyebrows/kickers acima do título principal, setas Unicode genéricas e cards/pills flutuantes na hero.
- Topografia interativa de isolinhas em Canvas 2D com pausa automática fora da viewport e suporte integral a `prefers-reduced-motion` e `forced-colors`.
- Equipe real, origem acadêmica visível (UnB / AI Lab UnB) e marcas externas reconhecíveis.

**Escopo e fontes.** Captura inicial em 03/11/2026, refinada em 04/11/2026 e atualizada em 27/11/2026 após o revamp da hero section (`Hero.tsx`, `CarbonTopography.tsx`, `HomePage.tsx`, `Topbar.tsx`, `index.css`, `landing.css`, `App.css`, `workspace.css`, `index.html`, `App.tsx`). Fontes auto-hospedadas em `frontend/public/fonts/` (`orbitron-latin.woff2` e `instrument-sans-latin*.woff2`) com `preload` no `<head>`.

## Colors

Uma paleta de preto puro, preto mineral e cinzas esverdeados derivados sustenta um único acento verde vivo (`#00e599`), aplicado por blocos sólidos sem gradientes decorativos na hero. Os valores canônicos estão no frontmatter; as descrições abaixo definem seus papéis.

### Primary

- **Verde de marca — `accent` (`#00e599`):** parte `"Trace"` do wordmark monolítico, ação primária, foco visível, navegação selecionada, números de emissão e curvas-índice da topografia.
- **Verde profundo — `accent-dark` (`#00b377`):** estado pressionado (`:active`) da ação principal e apoio em barras de progresso.
- **Verde de interação — `accent-hover` (`#33ecad`):** resposta `:hover` das ações principais.

### Hero Surface & Solid Ink Roles (Colorize — 27/11/2026)

- **Preto mineral — `hero-surface` (`#040705`):** superfície sólida integral da hero (sem gradientes).
- **Preto mineral elevado — `hero-surface-elevated` (`#0a120d`):** estado `:hover` de superfícies interativas escuras (`.nav-access`, `.hero-motion-control`).
- **Linha estrutural — `hero-hairline` (`#1a2d22`):** divisórias arquitetônicas da hero, grade das fontes contempladas e borda inferior da topbar na home.
- **Linha interativa — `hero-hairline-strong` (`#4c745e`):** borda de `.nav-access` e sublinhado de `.hero-secondary-link` (contraste `4.05:1` sobre `#040705` e `4.21:1` sobre `#000000`, aprovado em WCAG 1.4.11 ≥ 3:1).
- **Branco mineral — `hero-ink` (`#f2f6f3`):** parte `"Carbon"` do wordmark, declaração principal e nomes das fontes (contraste `18.55:1` sobre `#040705` — AAA).
- **Prata esverdeado — `hero-ink-secondary` (`#a7bab0`):** descrição de apoio da hero (contraste `9.92:1` — AAA).
- **Cinza mineral — `hero-ink-muted` (`#849a8e`):** metadados de unidade/escopo, nota de convite corporativo e controle de movimento (contraste `6.74:1` — AA+).
- **Tinta sobre acento — `hero-cta-ink` (`#03100a`):** texto da ação primária sobre `#00e599` (`11.70:1` — AAA), `#33ecad` (`13.11:1`) e `#00b377` (`8.52:1`).

### Neutral (Workspace & Seções Complementares)

- **Preto de base — `bg` (`#000000`):** fundo geral da aplicação e texto sobre botões operacionais verdes.
- **Preto suave — `bg-soft` (`#0e0e0e`):** campos, conteúdo recolhível e áreas internas de suporte.
- **Grafite de superfície — `card` (`#141414`):** base dos cards operacionais.
- **Linha de grafite — `line` (`#262626`):** divisórias discretas da área autenticada.
- **Contorno de controle — `control-border` e `control-border-hover`:** limites distinguíveis dos campos e ações secundárias.
- **Branco de leitura — `text` (`#f3f4f6`):** títulos e informação prioritária.
- **Cinza auxiliar — `muted`, `landing-text-muted` e `landing-caption`:** rótulos e apoio editorial.
- **Verde de seleção — `selected-bg` e `selected-border`:** navegação ativa e confirmações contextuais.
- **Superfície institucional — `institution-bg` e `institution-border`:** apresentação escura das marcas UnB e AI Lab UnB.
- **Preto translúcido — `topbar-bg`:** barra superior fixa, com desfoque de fundo.

### Estados e exceções de marca

- `status-loading*` usa azul; `status-success*` usa verde; `status-error*` usa vermelho, sempre acompanhados de texto ou ícone.
- `google-*` documenta a variante escura do acesso Google (`Google Sans Button` e "G" colorido exclusivos).
- As cores das fotos da equipe e dos símbolos institucionais (UnB e AI Lab UnB) não introduzem novos acentos de interface.

**The Black and Green Rule.** Preservar a base preta/preto mineral e o acento verde sólido `#00e599` ao ampliar a interface. Não introduzir gradientes decorativos nem novas cores de marca na hero.

**The Brand Exception Rule.** Manter as cores de identidade de Google, UnB e AI Lab UnB. No rodapé, a adaptação branca se aplica ao texto `.lab`; o símbolo `A` conserva suas cores.

## Typography

**Display Font (Hero Wordmark):** `Orbitron` (auto-hospedada em `/fonts/orbitron-latin.woff2`, fonte variável `400–900` usada em peso `650`, caixa alta, `letter-spacing: 0.045em`), reservada exclusivamente ao wordmark monolítico `CARBONTRACE` na hero section.

**Body & UI Font:** `Instrument Sans` (auto-hospedada em `/fonts/instrument-sans-latin*.woff2`, pesos `400–700`), com fallback para `"Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif`. Usada em títulos de seção (`h2`), declarações editoriais, navegação, corpo, botões e formulários.

**Mono / Measurement Font:** `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` usada apenas em dados técnicos reais: metadados de unidade/escopo (`kWh · Escopo 2`, `L · Escopo 1`, `kg · Escopo 1`) e detalhes de conexão da API.

**Character:** contraste arquitetônico entre o wordmark geométrico/cinético em caixa alta (`Orbitron 650`) e a precisão limpa de `Instrument Sans`. Sem kickers ou eyebrows acima do `<h1>` na hero; o nome da marca sustenta o primeiro plano sozinho. Fórmulas químicas como `CO₂e` usam `<sub className="chem-sub">2</sub>` para renderizar o dígito na mesma família tipográfica sem fallback de glifo.

### Hierarchy

- **Hero Wordmark (`h1`):** `clamp(1.35rem, 9.75cqw, 7.65rem)` dentro de `.hero-monolith` com `container-type: inline-size`, garantindo presença de largura total no desktop (`~121px` em `1440px`) e ajuste exato sem corte horizontal em telas de `320px` a `412px`.
- **Hero Lead:** `clamp(1.18rem, 1.8vw, 1.48rem)`, peso `500`, `max-width: 38ch`.
- **Hero Description:** `1rem`, `line-height: 1.65`, `max-width: 52ch`.
- **Headline (`h2`):** `clamp(2rem, 3.5vw, 3.2rem)` em `Instrument Sans` `650`, preservando legibilidade em títulos multi-linha em português com diacríticos.
- **Title (Workspace):** `clamp(1.7rem, 3vw, 2.3rem)`.
- **Piso de legibilidade:** metadados de fonte (`.hero-source-meta`), nota de acesso, links de navegação, controle de movimento e legendas institucionais mantêm mínimo de `0.875rem` (`14px`).
- **Valores:** números de emissão e unidades usam `font-variant-numeric: tabular-nums`.

## Layout

O container compartilhado `.wrap` usa `width: min(1240px, calc(100% - 2rem))`, centralizado, garantindo margem lateral mínima de `16px` em dispositivos móveis mesmo com `scrollbar-gutter: stable`.

- **Hero pública (`Hero.tsx`):** composição vertical em três camadas ancoradas por linhas estruturais sólidas (`1px solid var(--hero-hairline)`):
  1. Monólito full-width `CarbonTrace` (`container-type: inline-size`).
  2. Grade editorial assimétrica (`1.25fr auto`): declaração factual + descrição à esquerda; ação primária, link secundário (`/#como-funciona`) e nota de convite corporativo à direita.
  3. Linha de base estática (`Fontes contempladas`) com as 4 fontes reais em 4 colunas no desktop e grade 2×2 abaixo de `760px`.
- **Acesso:** introdução e formulário em duas colunas de proporção `0.9:1`.
- **Área de trabalho:** coluna lateral fixa de `220px`, conteúdo flexível e intervalo `workspace-gap`.
- **Rodapé:** texto de origem e painel institucional UnB / AI Lab UnB lado a lado.

### Breakpoints atuais

| Largura máxima | Comportamento observado |
| --- | --- |
| 1050 px | Grade editorial da hero empilha em 1 coluna com ações alinhadas à esquerda; rótulo `Fontes contempladas` passa acima da grade de 4 colunas; equipe vai para 3 colunas |
| 850 px | Navegação de trabalho vira duas opções horizontais; trilha de cálculo vira 1 coluna |
| 760 px | Menu público recolhível; hero com `min-height: auto` e grade de fontes em 2×2; seções sobre, funções, acesso e rodapé empilhadas; equipe em 2 colunas |
| 560 px | Ações da hero empilham com botão primário em largura total (`100%`) para alcance confortável do polegar em smartphones modernos (`360px–560px`); etapas de coleta compactas |
| 400 px | Proteção de largura do grid de autenticação |
| 390 px | Ajustes finos de avatares da equipe e painel de acesso |

O foco de rota em `App.tsx` usa `main.focus({ preventScroll: true })` para preservar a acessibilidade de teclado sem rolar o conteúdo por baixo da barra superior fixa.

## Elevation & Depth

Na hero, a profundidade é construída exclusivamente por composição tipográfica, linhas estruturais de `1px` e curvas de nível cartográficas sólidas em `<canvas>` — sem sombras projetadas, sem halos coloridos e sem gradientes decorativos.

### Shadow Vocabulary

- **Hero:** `box-shadow: none` e `background-image: none` em todos os elementos.
- **Card de base (operacional):** `0 18px 40px rgba(0, 0, 0, 0.45)`, removida na área de trabalho e no acesso.
- **Menu mobile:** `0 15px 30px #000a` para separar o menu suspenso do conteúdo.
- **Foco:** contorno verde sólido de `3px` com deslocamento de `3px` (`:focus-visible`).

## Shapes

Os tokens de `rounded` distinguem funções: `6px` arquitetônico para ações públicas da hero, topbar e controle de movimento; cápsulas (`999px`) para ações operacionais e botão Google; `10px–14px` para campos, navegação e cards operacionais; círculo para fotos da equipe. Na hero não há cards, caixas decorativas nem badges em cápsula.

## Components

### Hero Actions & Navigation

- **Ação primária pública (`.hero-primary-btn`):** fundo sólido `#00e599`, texto `#03100a`, cantos `6px`, altura mínima `48px`, sem setas genéricas (`↗`). Hover usa `--accent-hover` com elevação de `-2px`; `:active` usa `--accent-dark`.
- **Ação secundária pública (`.hero-secondary-link`):** link textual direto para `/#como-funciona` (`"Ver como funciona"`), altura de toque `44px`, sublinhado nativo (`text-underline-offset: 0.38em`, cor `--hero-hairline-strong` com contraste ≥ 4:1, transição para `--accent` no hover). Sem setas genéricas (`↓`).
- **Acesso na topbar (`.nav-access`):** contorno sólido `--hero-hairline-strong` (`6px`), texto `--hero-ink`, sem seta genérica; hover em `--hero-surface-elevated` com borda e texto `--accent`.
- **Logo da topbar (`.brand-logo`):** assinatura horizontal em `/logo.png` (`2,7 KB`, `300×38`, monograma CT em `#00E599` + `CARBONTRACE` em caixa alta alinhado à `Orbitron`, altura `30px` em desktop e `22px` até `560px`), dentro do link com `min-height: 44px` e `aria-label="CarbonTrace — início"` (`alt=""` na imagem); favicon vetorial em `/favicon.svg` com monograma CT sobre `#040705`.

### Carbon Topography (`CarbonTopography.tsx`)

- **Renderização:** algoritmo Marching Squares determinístico em HTML5 Canvas 2D com 17 níveis de isolinhas, três cumes/selas assimétricos concentrados à direita/superior e zero alocações por célula no loop de desenho.
- **Interatividade:** reação suave ao ponteiro com amortecimento exponencial e retículo mínimo durante o movimento ativo; modulação de fase na rolagem acompanhada de parallax CSS progressivo (`@supports (animation-timeline: scroll())`) com sangria inferior de `32px`.
- **Disciplina de performance e acessibilidade:** DPR limitado a `2`, passo de grade adaptativo por largura, pausa automática via `IntersectionObserver` e `visibilitychange`, congelamento exato via `pausedRef` sem reiniciar o estado da animação, bloqueio estrito de `onScroll` quando pausado ou com `prefers-reduced-motion: reduce`, redesenho imediato em `resize` no modo estático e ocultação completa em `@media (forced-colors: active)`.

### Buttons, Google Access, Cards, Inputs, Chips, Team & Calculation Trail

Os demais componentes do sistema (botões operacionais, acesso Google com `Google Sans Button`, formulários, campos de senha com alternância acessível, chips de status, cards da equipe com links GitHub, rodapé institucional UnB / AI Lab UnB e trilha de cálculo de emissões com fatores versionados) preservam suas especificações consolidadas no frontmatter e nas revisões de 04/11/2026.

### Motion

Transições de interface ficam entre `150` e `220 ms`. A abertura da hero usa entradas exponenciais sutis (`cubic-bezier(0.16, 1, 0.3, 1)`, `680–760 ms`) para o monólito, linha estrutural e bloco editorial. Sob `prefers-reduced-motion: reduce`, todas as animações CSS, o parallax de scroll e a atualização do canvas são desativados automaticamente, mantendo um quadro topográfico estático nítido.

**The Motion Choice Rule.** Conservar o suporte rigoroso a `prefers-reduced-motion` e a pausa automática fora da viewport/aba oculta em qualquer evolução visual.

## Do's and Don'ts

### Do

- **Do** preservar a base preta/preto mineral (`#040705`), o verde sólido `#00e599`, o wordmark `CARBONTRACE` em `Orbitron 650`, `Instrument Sans` para interface, fotos da equipe e origem na UnB/AI Lab.
- **Do** manter a hero ancorada em fatos reais do produto (varejo/franquias, CO₂e, fatores versionados, 4 fontes com unidades e escopos reais, acesso por convite).
- **Do** usar `container-type: inline-size` + `cqw` para tipografia full-width responsiva sem clipping em mobile.
- **Do** manter contraste ≥ 4.5:1 para texto e ≥ 3:1 para bordas/sublinhados interativos (`WCAG 1.4.11`), alvos de toque ≥ 44px e foco visível sem corte por `overflow: hidden`.
- **Do** manter a pausa de movimento rigorosa (inclusive no scroll) e ocultar camadas `<canvas>` decorativas em `forced-colors: active`.

### Don't

- **Don't** usar frases genéricas de marketing ou AI slop (`"Conheça o impacto. Transforme o futuro."`, `"Consciência em cada dado"`, `"Conhecer. Para transformar."`).
- **Don't** adicionar gradientes decorativos, halos neon, setas Unicode genéricas (`↗`, `↓`, `→`), eyebrows acima do `<h1>` ou cards/pills flutuantes na hero.
- **Don't** misturar metadados estáticos de domínio com botões interativos na mesma grade sem separação visual clara.
- **Don't** aplicar `Orbitron` em parágrafos ou títulos `h2` longos em português com acentuação; reservar `Orbitron` ao wordmark principal.
- **Don't** recolocar painel branco atrás das logos institucionais, tornar monocromático o símbolo `A` do AI Lab UnB ou recolorir o `G` do Google.

### Histórico de revisões e pendências conhecidas

- **03–04/11/2026:** captura inicial, auditoria e refinamento geral de acessibilidade, formulários e contraste.
- **27/11/2026:** revamp completo da hero section via `/impeccable overdrive → colorize → critique → polish` (snapshot arquivado e fechado em `.impeccable/critique/2026-11-27T22-50-00Z__frontend-src-components-Hero-tsx.md`), verificado no Chromium em `1440×900`, `1280×720`, `1024×768`, `412×915`, `390×844`, `360×780` e `prefers-reduced-motion`.
- **Pendências remanescentes fora da hero:** testes em dispositivo físico, NVDA e Safari.

### Uso do complemento Impeccable

`.impeccable/design.json` complementa este arquivo com amostras e metadados históricos; para a hero section e tokens de tipografia/cor introduzidos em 27/11/2026, este `DESIGN.md` é a fonte canônica vigente.
