# Relatório formal de QA — CP4 / issue #50

**Candidato de código:** `56d2efa3b22ec58ab87757aeb3d7e71065d3231c`, branch DevOps, baseado em `main` `6dd39332bbd4bbd260aecbd40fdd39ce31ad19f9`.

**Consolidação:** 05/12/2026. Os arquivos preservam os timestamps UTC emitidos pelas ferramentas; não se deve interpretar o nome da pasta como data de deploy. Este é um relatório candidato local, ainda não o aceite pós-deploy do mesmo SHA em produção. O commit documental posterior acrescenta evidências e testes do gate, sem mudança de comportamento do produto.

**Responsável pela execução:** QA/DevOps, a pedido de Felipe Moreira. Revisão de severidade com Thomas e validação de Luís sobre o ensaio individual de Felipe ainda precisam de confirmação registrada. Não fecha automaticamente a issue #50.

## Ambiente, comandos e artefatos

Python 3.12, Node 24, Linux Cloud, Chromium do sistema, Docker Compose com Auth e Firestore Emulator (`demo-carbontrace`). Portas locais: API 18000, Firestore 18080, Auth 19099 e frontend Vite 3000. Imagens oficiais Python/Node com dependências montadas em override temporário: o build integral com armazenamento Docker VFS excedeu o disco disponível. Nenhuma carga foi dirigida à nuvem.

Comandos reproduzíveis e limites: [qa/README.md](../../qa/README.md) e [cenário k6](../../qa/k6/README.md). Os artefatos selecionados estão em [evidencias/56d2efa](evidencias/56d2efa). Fixtures com tokens, credenciais e backup de dados não são publicadas.

| Validação | Resultado observado | Evidência |
| --- | --- | --- |
| Backend completo após atualização de dependências | 593 aprovados; 2 avisos, sem falhas | [JUnit](evidencias/56d2efa/junit-backend.xml) |
| Cobertura global | 1535/1613 linhas = 95,16%; alvo 60% | [Cobertura XML](evidencias/56d2efa/coverage.xml) |
| Domínio | 339/342 linhas = 99,12%; alvo 80% | Mesmo XML, apenas `dominio/` |
| Ferramentas QA | 10 aprovados; tipos de backup, arquivo exclusivo/privado e gate com exit code de aprovação/reprovação | [JUnit QA](evidencias/56d2efa/junit-qa-tools.xml) |
| Frontend | ESLint, 74 Vitest + 2 testes decimais e build aprovados | Comandos em QA; conferir novamente no CI do PR |
| Auditoria Python resolvida de requirements | Zero vulnerabilidades conhecidas | [pip-audit](evidencias/56d2efa/pip-audit-resolved.json) |
| Auditoria npm, incluindo desenvolvimento | Zero altas/críticas; exit code 0 | [npm audit](evidencias/56d2efa/npm-audit.json) |
| Security Rules e backend explícito | 9 aprovados, nenhum skip | [JUnit deny-all](evidencias/56d2efa/junit-deny-all.xml) |
| J4 integrado | Todos os oito grupos aprovados | [Log J4](evidencias/56d2efa/j4-emulador.log) |
| E2E reais J1–J5 e interrupção/recuperação da API | 3 aprovados | [JUnit E2E](evidencias/56d2efa/junit-e2e.xml), [log](evidencias/56d2efa/e2e-real.log) |
| UI + E2E reais, rodada conjunta | 14 aprovados, 1 comparação visual divergente | Ver limitações abaixo; não declarada como suíte inteira verde |

## 1. Partições de equivalência e valores de fronteira (EP/BVA)

A suíte backend cobre competência inválida, decimais negativos/zero/positivos, unidade e fonte incompatíveis, conversões, arredondamento HALF_EVEN e limites de paginação. O roteiro J4 confere soma decimal exata, zero explícito versus coleta ausente, menos de três elegíveis, mediana zero e desvios exatamente ±50% sem alerta versus estritamente maiores com alerta. A suíte real confirma a recusa de quantidade negativa e o fluxo de correção/cancelamento.

Referências: `test_api_validacao.py`, `test_dominio_numeros.py`, `test_dominio_calculo.py`, `test_dominio_agregacao.py` e `backend/scripts/validar_j4_emulador.py`.

## 2. Contrato OpenAPI e integração com emuladores

O CI conserva o lint Redocly do contrato normalizado em `docs/api/openapi.yaml`. A suíte backend valida schemas/respostas e as jornadas reais percorrem API, Auth e Firestore Emulator. Os resultados reais não são confundidos com os testes de interface que interceptam HTTP. O lint local Redocly aprovou o contrato estático, com quatro warnings; divergência entre contrato estático e schema gerado deve ser revisada antes do aceite final.

## 3. Autorização e isolamento

`test_autorizacao.py` exige inventário de todas as rotas, autenticação, papel permitido/recusado e respostas sem detalhes internos; `test_isolamento_tenant.py` cobre acesso entre empresas, incluindo snapshots e exportações. A suíte real confirma conta B sem acesso ao lançamento da conta A e exportação alheia recusada. As Security Rules recusam acesso direto mesmo com usuário autenticado (9 casos reais com emulador).

“100%” refere-se ao inventário automatizado de rotas e à matriz coberta; não é uma declaração de ausência absoluta de vulnerabilidades. Segurança de dependências é verificada separadamente pelo gate.

## 4. Falhas, timeouts e cold start

O teste real interrompe somente o backend Compose desta execução, confere a interface indisponível e sua recuperação após reinício. Testes de readiness cobrem falha da dependência e recuperação, timeout Firestore 3 s sem retries; CORS permite `Idempotency-Key` e recusa origem desconhecida.

**Cold start real do Render:** Felipe relatou retomada em 18 segundos, sem falha, na validação anterior do CP3. É evidência histórica relatada pelo executor, sem novo cronômetro anexado nesta rodada. Não substitui medição do candidato publicado. Antes de novo ensaio, pausar o monitor de 5 minutos e coordenar ausência de tráfego; reativá-lo ao concluir. Não declarar inatividade de 15 minutos enquanto o monitor estiver acessando `/readyz`.

## 5. Carga local k6

20 VUs por 60 s, instância inicializada, 2210 iterações, 8843 requisições HTTP e 8840 checks aprovados. Nenhuma falha HTTP. p95 leituras **290,20 ms** (limite 800); p95 escritas **132,47 ms** (limite 1500). Um smoke J4 ocorreu brevemente em paralelo; os limites passaram também com esse tráfego adicional.

[Resumo k6](evidencias/56d2efa/k6-summary.json) e [log](evidencias/56d2efa/k6.log). Os Trends combinam os endpoints de leitura/escrita do cenário, não representam cada endpoint individual nem desempenho da instância Free do Render.

## 6. E2E, regressão, concorrência e pós-deploy

E2E real: login, cadastro, negativo recusado, consumo com chave de idempotência, recarga, fator original, autoria, correção, cancelamento, desativação, logout, isolamento, geração de snapshots, filtros, versões preservadas, CSV/PDF e recuperação real da API. Testes backend incluem regressões de concorrência/idempotência e congelamento de snapshots; os 593 casos passaram.

Os arquivos [CSV](evidencias/56d2efa/exemplo-snapshot.csv) e [PDF](evidencias/56d2efa/exemplo-snapshot.pdf) foram baixados da API local real pela jornada J5. Contêm dados sintéticos e fator de fixture `qa`: total **400.000 kg CO₂e**, mediana **100.000**, regiões **200.000/200.000**. O PDF foi reaberto com pypdf e o CSV inspecionado. Não são documentos de produção nem fatores homologados.

Lighthouse de Heitor: [cinco relatórios](../frontend/evidencias/cp4/lighthouse/) e [contexto da execução](../frontend/evidencias/cp4/validacao.md). Evidenciam **acessibilidade 100/100** nas rotas testadas na rodada anterior. Não representam performance 100/100 nem nova auditoria em produção deste candidato. Repetir na versão publicada para o aceite final que exigir essa referência.

[Smoke público da baseline 6dd3933](evidencias/56d2efa/smoke-producao-6dd3933.json): os dois sites e versões, healthz e readyz responderam corretamente; duração da sonda 1,82 s. Essa duração não é cold start ou tempo de rollback. O candidato 56d2efa ainda não foi publicado.

### Limitação visual encontrada

A rodada conjunta teve 14 aprovações e 1 falha no snapshot desktop de `ui.spec.ts:397`. A imagem de referência foi produzida em outro ambiente de navegador; a execução usou Chromium do sistema, sem versão Playwright fixada. A causa não está isolada entre renderização do ambiente e regressão visual. Não atualizar o golden automaticamente. Reexecutar com a versão de navegador Playwright esperada e submeter o diff ao responsável frontend antes de declarar a suíte visual aprovada. Os três E2E reais passaram separadamente depois dessa rodada. A repetição isolada confirmou altura esperada 2371 px versus 2393 px obtidos; [imagem atual](evidencias/56d2efa/dashboard-cp4-desktop-actual.png), [referência](evidencias/56d2efa/dashboard-cp4-desktop-expected.png) e [diff](evidencias/56d2efa/dashboard-cp4-desktop-diff.png) foram preservados para revisão.

## Pipeline e prova controlada

O código implementa mínimos global/domínio, auditorias bloqueantes e upload de artefatos com `always()`. Hosting e Render incluem `security-audit` em `needs`. A auditoria Python inicial encontrou alertas em fpdf2, pytest, pypdf e Starlette; as dependências foram atualizadas e os 593 testes repetidos. Nenhuma exceção CVE foi adicionada.

**CA-01 validada no CI remoto:** [run verde do PR #71](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/47737905486), head `f66f059`. Gates de cobertura e ferramentas QA, auditorias Python/npm, Rules, lint, build, Gitleaks, publicação de preview e smoke aprovados. Artefatos backend e auditorias disponíveis no run com retenção de 14 dias. A integração GitHub foi reconectada e o bloqueio HTTP 403 anterior foi resolvido.

**CA-02 executada:** [PR #72](https://github.com/AI-Lab-G5/CarbonTrace/pull/72), de `qa/prova-bloqueio-50` para DevOps, fechado **sem merge**. Base `f66f059`, head final `e4100a8`. No [run de prova](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/47739023586), Ruff passou e o pytest falhou exatamente por `AssertionError: CA-02: falha deliberada; nao integrar este PR`: **1 failed, 593 passed**. Cobertura 95,16%, JUnit e coverage XML gerados; dois arquivos enviados pelo upload `always()`, artefato ID `16025211015`. Auditorias e demais verificações passaram. Hosting ficou `skipped`, sem publicação do preview nesse run.

A primeira rodada foi barrada pelo Ruff B011 (`assert False`) antes do pytest. O teste de prova foi ajustado para `raise AssertionError`, resultando na evidência acima. Nenhum teste quebrado foi incorporado à branch de entrega. [Resumo estruturado da prova](evidencias/56d2efa/prova-bloqueio-ci.json).

Render também ficou `skipped`, mas é excluído de qualquer PR por sua condição de evento. Não se usa esse resultado isolado como prova do gate de produção; ambos os deploys têm os jobs de qualidade e `security-audit` em `needs`. Confirmar as regras de proteção da branch com o administrador continua sendo uma conferência operacional distinta.

### Triagem adicional da diferença visual — 06/12/2026 (Brasília)

Repetição com Playwright **1.64.1** e seu Chromium **156.0.8078.4**: tanto a candidata `f66f059` quanto a baseline `main` `6dd3933` falham contra a imagem de referência de 2371 px. As duas capturas têm **1280 × 2374 px**, e a comparação entre elas encontra somente **17 pixels diferentes em 3.038.720 (0,00056%)**. Não há alteração em `frontend/src` ou `frontend/package-lock.json` entre a baseline e a candidata.

Isso identifica a divergência como **preexistente neste ambiente, não introduzida pelo PR #71**. Não significa que o teste visual passou. O golden permanece intacto; a equipe frontend deve decidir sua portabilidade/ambiente de referência. [Medição](evidencias/56d2efa/comparacao-visual.json), [baseline](evidencias/56d2efa/dashboard-baseline-main-pinned.png), [candidata](evidencias/56d2efa/dashboard-candidata-pinned.png) e logs `visual-baseline.log`/`visual-pinned.log` na pasta de evidências.

## Checklist honesto de aceite

- CA-01: implementação e CI remoto aprovados no run vinculado; proteção de branch a confirmar com o administrador.
- CA-02: prova remota executada e registrada; PR #72 fechado sem merge.
- CA-03: executada e aprovada localmente, com contexto acima.
- CA-04: relatório, exemplos e rastreabilidade preparados; diferença visual isolada como preexistente neste ambiente; faltam revisão frontend/Thomas e provas finais do candidato em produção.
- CA-05: **backup de produção e rollback/retorno executados individualmente por Felipe em 07/12**; resultados abaixo. JSONs locais e horários absolutos anexados, com aritmética conferida. Faltam validação/aceite de Luís e da adaptação Spark pelo PO. Não se declara participação de Luís ao vivo.
- CA-06: auditoria formal baseada nas capturas datadas de 02/12, com top 3, contenção e contingência; atualizar os painéis se o aceite exigir posição financeira de 05/12.

A issue deve permanecer aberta até os responsáveis anexarem as evidências restantes.

## Backup sintético da ferramenta

A execução adicional no emulador exportou **9.023 documentos**, com SHA256 `3b74d5c70a2ec4a47d47cfc9eafe8766bf156e4152b5573781ede851b7e72469`. O JSON privado ficou fora dos artefatos versionados. Este teste comprova a ferramenta contra o emulador; não constitui backup de produção nem prova de restauração.

## Ensaio real e backup de produção — 07/12/2026

Felipe executou no próprio computador, com orientação do Codex, e confirmou que Luís não acompanhou. Backup concluído antes da operação: **97 documentos**, arquivo privado `firestore-20261207T032015Z.json`, hash SHA256 `810185fbc3079f40cfc118c197fa45fecfd9e2828016fcc8ff6c550b70e011a7` informado pela ferramenta local. O conteúdo de produção não foi enviado ao chat nem versionado.

Baseline `6dd3933` → versão anterior `dcdcd236` nos dois sites e na API, smoke aprovado em **194 segundos (3 min 14 s)**. Depois, retorno à baseline `6dd3933` nos três serviços, smoke aprovado em **109 segundos (1 min 49 s)**. São intervalos distintos informados pelo executor; não se declara a soma como duração ponta a ponta, nem esses tempos como cold start. Eles incluem acionamentos manuais e interação com a orientação.

Uma [sonda independente posterior](evidencias/operacao-2026-12-07/smoke-independente-pos-ensaio.json) verificou seis respostas HTTP 200 e SHA final correto, com Firestore pronto. O [registro estruturado](evidencias/operacao-2026-12-07/registro-ensaio.json) distingue resultados relatados pelo executor da verificação independente. Detalhes e versões Hosting no [runbook, seção 8](../runbook-rollback.md).

Evidências locais coletadas: [antes](evidencias/operacao-2026-12-07/rollback-antes.json), [restaurado](evidencias/operacao-2026-12-07/rollback-restaurado.json), [retorno](evidencias/operacao-2026-12-07/rollback-retorno-atual.json) e quatro arquivos epoch na mesma pasta, transcritos da saída fornecida por Felipe. Horários BRT: rollback **01:14:19–01:17:33** (194 s), retorno **01:18:11–01:20:00** (109 s). Há 38 s entre as medições; ciclo de 341 s incluindo esse intervalo, sem inferir indisponibilidade contínua. Pendências: revisão de Luís e aceite da execução individual para a CA-05; vincular o alinhamento da adaptação de exportação JSON no Spark com o PO/professor. Não foi executada restauração do banco a partir do backup. Esse ensaio valida a baseline pública `6dd3933`, não publica automaticamente a candidata do PR #71.
