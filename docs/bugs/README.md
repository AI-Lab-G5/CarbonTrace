# Classificação e situação dos bugs — CarbonTrace (CA-03 / CP4)

**Revisão candidata avaliada:** `211ab60` (`main`, merge do PR #52; baseline de deploy verificado em `765edbf`, PRs #41–#45, [run 45728384489](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/45728384489))
**Data da revisão:** 29/11/2026

## Resumo de severidade e status

| Severidade | Abertos | Fechados / Resolvidos |
| --- | ---: | ---: |
| Crítica | **0** | 0 |
| Alta | **0** | 4 (`BUG-001`, `BUG-004`, `BUG-005`, `BUG-006`) |
| Média | **0** | 2 (`BUG-002`, `BUG-003`) |
| Baixa | **0** | 0 |
| **Total** | **0** | **6** |

> Resultado para o **CA-03 (CP4)**: **zero bugs críticos ou altos abertos** na versão candidata `211ab60`.

## Inventário de `docs/bugs/BUG-xxx.md`

| ID | Título | Severidade | Estado atual | Correção e evidência |
| --- | --- | --- | --- | --- |
| [BUG-001](BUG-001.md) | Jornadas J1–J3 não percorríveis pela interface | Alta | **Fechado** | Integrado à `main` (PRs #41–#45 `765edbf`, PR #52 `211ab60`); J1–J3 validados na URL pública (`https://carbontrace-c6fd6.web.app`), E2E e Vitest. |
| [BUG-002](BUG-002.md) | Interface consulta endpoint inexistente e exibe API indisponível | Média | **Fechado** | Integrado à `main`; `ApiStatus.tsx` consulta `/healthz` e `/readyz`, com timeout ampliado para 90 s em `0ac679d` (PR #51/#52) para tolerar *cold start*. |
| [BUG-003](BUG-003.md) | Ambiente limpo subia sem fatores e sem contas de demonstração | Média | **Fechado** | Corrigido no PR #30 (`8de3236`) via `seed_contas.py` e serviço `seed` no Compose. |
| [BUG-004](BUG-004.md) | Emulador e backend usavam project IDs diferentes | Alta | **Fechado** | Corrigido em `9e8275f` e reforçado em `59b150d` (`auth.py` com `projectId` explícito para Firebase Admin). |
| [BUG-005](BUG-005.md) | Security Rules permitiam leitura direta de fatores | Alta | **Fechado** | Rules reduzidas a `deny-all` puro no PR #30 (`qa/test_deny_all.py`, 9 casos no CI) e leitura direta bloqueada com HTTP 403 em produção. |
| [BUG-006](BUG-006.md) | Consolidação da rede limitada ao primeiro lançamento ou sem cobertura | Alta | **Resolvido** | Validado em `backend/tests/test_api_consolidado.py` e sucedido em J4 por `/v1/snapshots` e `/v1/agregados` (`backend/scripts/validar_j4_emulador.py`). |

## Defeitos adicionais corrigidos durante a validação do CP3/CP4 (#37 e #51)

Os defeitos encontrados na validação integrada de J4 e na publicação não permanecem abertos na versão candidata `211ab60`:

1. **Inicialização do Firebase Admin sem `projectId` explícito em `backend/app/auth.py`:** corrigido no commit `59b150d` (PR #45).
2. **Arredondamento do percentual antes da decisão de alerta (`±50%`):** corrigido no commit `59b150d` (PR #45); agora `±50%` exato não alerta e desvios estritamente maiores que 50% (ex.: `±50,001%`) alertam (`test_dominio_agregacao.py` e `validar_j4_emulador.py`).
3. **Timeout de 8 s / 15 s incompatível com *cold start* do Render Free:** ampliado para 90 s em `frontend/src/components/ApiStatus.tsx` e `frontend/src/api.ts` no commit `0ac679d` (PR #51 / PR #52 `211ab60`), com testes `api-status.spec.tsx` e `api.spec.ts`.

## Observação histórica de escopo (29/11/2026)

Itens funcionais ainda pendentes no backlog ou na issue [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37) (integração do dashboard J4 na interface pública [#36](https://github.com/AI-Lab-G5/CarbonTrace/issues/36), exportação J5 `CT-M10`, mapeamento de Macrorregião IBGE via UF em `snapshots.py`, medição real de *cold start*, testes públicos de token expirado/papel/snapshots, índices/rollback `#34` e preview de homologação separado) são acompanhados como entregas de backlog/pendências na rastreabilidade, e não como bugs abertos não triados.

## Reteste candidato CP4 — 05/12/2026

[Relatório candidato 56d2efa](../testes/relatorio-56d2efa.md): BUG-001 e BUG-002 retestados com três E2E reais aprovados, incluindo persistência e recuperação após queda da API. As severidades históricas dos seis bugs são mantidas; o quadro de 29/11 acima não é um inventário novo validado pelo PO.

| Achado atual | Classificação proposta | Situação |
| --- | --- | --- |
| Divergência de screenshot desktop usando Chromium do sistema | Baixa, visual, a confirmar com Thomas/frontend | Reproduzida também em main com Chromium do Playwright; candidata/main diferem em apenas 17 pixels (0,00056%). Preexistente neste ambiente, não introduzida pelo PR #71. Golden mantido; revisão frontend/Thomas pendente. |
| Dependências Python com alertas de segurança | Alta, dependências | Atualizadas; 593 testes passam e auditorias aprovadas também no CI remoto do PR #71. |
| Ausência de acesso de escrita da integração GitHub | Bloqueio operacional, não defeito do produto | Resolvido após reconexão: PR #71 publicado e prova #72 executada e encerrada sem merge. |

Nenhum novo defeito crítico funcional foi observado nos percursos executados. A confirmação de **zero críticos abertos** exige a revisão consolidada com Thomas; não é inferida apenas da contagem histórica. A issue #37 está fechada. J4, J5, CORS e preview possuem evidências posteriores no relatório CP3 e no candidato; a antiga lista de pendências acima deve ser lida com sua data original.
