<p align="center"><img src="frontend/public/favicon.svg" width="64" alt="Logo do CarbonTrace"></p>
<h1 align="center">CarbonTrace</h1>
<p align="center">Inventário de emissões para redes de varejo e franquias</p>

<p align="center">
  <a href="https://github.com/AI-Lab-G5/CarbonTrace/actions/workflows/ci.yml"><img src="https://github.com/AI-Lab-G5/CarbonTrace/actions/workflows/ci.yml/badge.svg" alt="Integração contínua"></a>
  <a href="https://ai-lab-g5.github.io/documentacao/"><img src="https://img.shields.io/badge/Documentação-MVP-176447" alt="Documentação do MVP"></a>
  <img src="https://img.shields.io/badge/AI%20Lab%20Makers-G5-263D39" alt="AI Lab Makers, grupo G5">
</p>
<p align="center">
  <a href="https://carbontrace-c6fd6.web.app"><strong>Aplicação em produção</strong></a> ·
  <a href="https://ai-lab-g5.github.io/documentacao/"><strong>Documentação</strong></a> ·
  <a href="#executar-a-aplicação-localmente-com-makefile"><strong>Execução local</strong></a> ·
  <a href="#calendário-do-mvp"><strong>Calendário</strong></a>
</p>

<img src="docs/readme/inicio.png" width="100%" alt="Página inicial do CarbonTrace em desktop">

<details>
<summary>Ver a tela de entrada no celular</summary>
<p align="center"><img src="docs/readme/entrada.png" width="280" alt="Tela de entrada do CarbonTrace em um celular"></p>
</details>

## Sobre o produto

O **CarbonTrace** é uma plataforma web entregue para redes de varejo e franquias registrarem os consumos mensais de suas unidades, calcularem emissões de gases de efeito estufa (Escopos 1 e 2) com fatores versionados e consolidarem resultados auditáveis.

O MVP atende integralmente às **cinco jornadas** (`11/11` requisitos Must entregues):

1. **J1 — Organizar lojas e fontes:** cadastrar, editar, desativar unidades e configurar fontes esperadas (`eletricidade`, `diesel`, `gasolina` e `glp`).
2. **J2 — Registrar e corrigir consumos:** validar entradas (`Decimal`, tetos pós-conversão, faixa `2025-01..atual`, `Idempotency-Key`), corrigir retroativamente com motivo e cancelar logicamente preservando histórico.
3. **J3 — Calcular e reproduzir emissões:** aplicar fatores versionados (`v1`/`v2`), arredondamento `ROUND_HALF_EVEN` em 3 casas decimais e recálculo exato.
4. **J4 — Acompanhar a rede:** consolidar snapshots imutáveis, agrupar por **Macrorregião IBGE via UF**, filtrar, ranquear lojas e destacar outliers (`abs(desvio) > 50%` da mediana).
5. **J5 — Compartilhar resultados:** exportar **PDF** e **CSV** diretamente do mesmo snapshot preservado.

## Tecnologias

![React](https://img.shields.io/badge/React-183444?logo=react) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![Vite](https://img.shields.io/badge/Vite-6245B5?logo=vite&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-007E70?logo=fastapi&logoColor=white) ![Firebase](https://img.shields.io/badge/Firebase-923900?logo=firebase&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-145892?logo=docker&logoColor=white)

| Camada | Implementação |
| --- | --- |
| [Interface](frontend/) | React e TypeScript com Vite. Nginx atua como proxy reverso de `/api/*` no container. |
| [API](backend/) | FastAPI com Python 3.12, aritmética `Decimal` e exportação síncrona em PDF e CSV. |
| [Serviços locais](emulator/) | Emuladores de Firebase Authentication e Cloud Firestore, com [Security Rules `deny-all`](firebase/). |
| [Qualidade e carga](qa/) | Testes `deny-all`, auditoria de cobertura, backup do emulador e testes de carga `k6`. |

## Executar a aplicação localmente (com Makefile)

O `Makefile` na raiz do repositório é compatível com **Windows, Linux e macOS** e automatiza a criação dos arquivos `.env`, a verificação do Docker e a subida de toda a stack (Emuladores Firebase, Seed, Backend FastAPI e Frontend React/Vite).

### Pré-requisitos

- **Git** e **Docker** (Docker Desktop no Windows/macOS ou Docker Engine no Linux) em execução
- **Make** instalado (`make --version`)

### Passo a passo

```bash
# 1. Clone o repositório e entre na pasta
git clone https://github.com/AI-Lab-G5/CarbonTrace.git
cd CarbonTrace

# 2. Prepare os arquivos .env e construa as imagens Docker
make setup

# 3. Suba toda a stack local (emuladores, seed, API e frontend)
make dev
```

Com a stack no ar, acesse:

- **Frontend:** <http://localhost:3000>
- **Backend API:** <http://localhost:8000>
- **Swagger / OpenAPI:** <http://localhost:8000/docs>
- **Firebase Emulator Suite:** <http://localhost:4000>

#### Contas de demonstração (criadas automaticamente pelo seed)

| E-mail | Senha | Empresa |
| --- | --- | --- |
| `demo-a@carbontrace.local` | `carbontrace-demo` | `empresa-a` |
| `demo-b@carbontrace.local` | `carbontrace-demo` | `empresa-b` |

#### Outros comandos úteis do Makefile

| Comando | Ação |
| --- | --- |
| `make dev-d` | Sobe a stack completa em segundo plano (*detached*). |
| `make dev-front` | Mantém emulador e backend no Docker e inicia o frontend local com Vite HMR. |
| `make logs` / `make ps` | Acompanha logs em tempo real / lista containers ativos. |
| `make stop` / `make down` | Para os containers / para e remove os containers. |
| `make seed` | Reexecuta os scripts de seed no emulador. |
| `make test` / `make test-frontend` | Executa testes do backend (`pytest`) / frontend (`npm test`). |
| `make lint-backend` / `make lint-frontend` | Executa `ruff` no backend / `eslint` no frontend. |
| `make docs-lint` | Normaliza e valida o contrato OpenAPI com Redocly. |

## Calendário do MVP

| Marco | Período em 2026 | Trabalho previsto |
| --- | --- | --- |
| [Sprint 1](https://github.com/AI-Lab-G5/CarbonTrace/milestone/1) | 04/10 a 18/10 | Definir o produto e a arquitetura e preparar a primeira integração entre interface e API. |
| [Sprint 2 · CP2](https://github.com/AI-Lab-G5/CarbonTrace/milestone/2) | 19/10 a 02/11 | As dez issues do CP2 reúnem cadastro de unidades e fontes, coleta mensal e cálculo com fatores versionados (J1–J3). |
| [Sprint 3 · CP3](https://github.com/AI-Lab-G5/CarbonTrace/milestone/3) | 02/11 a 16/11 | As issues #33 a #37 tratam da integração de J1–J4 em produção, do dashboard por região e mês e da validação do plano de custo zero. Demonstração em 15/11. |
| [Sprint 4 · CP4 e Demo Day](https://github.com/AI-Lab-G5/CarbonTrace/milestone/4) | 16/11 a 08/12 | As issues #46 a #50 cobrem o aceite de J1–J5, o contrato v0.4.0, as revisões de consumo, o dashboard e as exportações PDF/CSV. A validação inclui Lighthouse, carga com k6, rollback e auditoria de custos. CP4 em **29/11**. |

**03/12 · Apresentação prévia (remota).** A equipe apresenta aos professores uma versão praticamente finalizada do projeto.

**08/12 · Apresentação oficial.** A equipe apresenta o resultado final após concluir os pequenos detalhes e incorporar os ajustes sugeridos na prévia. O local e a programação serão divulgados posteriormente.

## Documentação e evidências

- [Site da documentação do MVP](https://ai-lab-g5.github.io/documentacao/) — visão de produto, backlog MoSCoW, ADRs, matriz de rastreabilidade e catálogo de defensibilidade.
- [Contrato OpenAPI v0.4.0](docs/api/openapi.yaml) — especificação completa da API implementada.
- [Relatório formal de QA (`56d2efa`)](docs/testes/relatorio-56d2efa.md) — `593` testes backend (`95,16%` cobertura global / `99,12%` domínio), `74` Vitest + `2` decimais, `9/9` `deny-all`, E2E real J1–J5 e carga `k6`.
- [Auditoria FinOps](docs/finops/README.md) — operação em **US$ 0,00** (Firebase Spark + Render Free + UptimeRobot).
- [Runbook de rollback](docs/runbook-rollback.md) — procedimento operacional e ensaio cronometrado.

## Glossário rápido

- **Unidade:** loja, filial ou franquia cujos consumos são registrados.
- **Competência:** mês de referência do consumo no formato `AAAA-MM` (`2025-01` até o mês corrente).
- **Fator de emissão:** fator versionado (`v1`/`v2`) que converte consumo em `kgCO2e` e permanece imutável nos lançamentos já gravados.
- **Tenant:** empresa isolada por `tenant_id` no token Firebase e por caminho `/tenants/{id}/` no Firestore sob Security Rules `deny-all`.
- **Revisão:** histórico imutável de criação, correção ou cancelamento de um lançamento.
- **Snapshot:** fotografia preservada de uma consolidação mensal que alimenta dashboard, ranking, mediana e exportações PDF/CSV.
