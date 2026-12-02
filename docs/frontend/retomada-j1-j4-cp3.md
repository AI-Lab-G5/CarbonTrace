# Retomada J1–J4 — CP3 (frontend #36)

## Atualização do PR #55

Os commits `ae45a68` e `e7adb0c` integram o filtro por unidade aplicado
antes da paginação e a completude gravada no snapshot. A interface
distingue zero lançado de ausência e identifica as fontes faltantes.
Unidades ativas com fontes configuradas e sem coleta ficam visíveis
sem posição no ranking. A geração não reescreve snapshots antigos.
O novo lançamento pede criação atômica e recebe 409 em caso de duplicata.
O PUT sem o novo parâmetro preserva a compatibilidade.

Foram aprovados 367 testes de backend, 70 testes de frontend, Ruff,
lint e build. Passaram os dois E2E de produto com API, Firestore e Auth
Emulator no Docker, usando o frontend compilado no host. J4 conferiu
filtro por unidade, fonte faltante, totais, região, mês e isolamento.
O cenário de reinício da API ficou fora da seleção desta rodada.

### Validação pública

- O [preview do PR #55](https://carbontrace-c6fd6--pr55-feat-front-dashboard-15wnrhek.web.app/)
  declarou o SHA `e1c21b2` e mostrou “Preview indisponível”. O workflow
  precisa das variáveis `PREVIEW_*`, de uma API e de um projeto Firebase
  de homologação separados, com Auth e CORS para a origem do preview.
- [Produção](https://carbontrace-c6fd6.web.app/) e Render declararam
  `211ab60`. Health e readiness retornaram 200. O preflight aceitou a
  origem do Hosting e recusou com 400 a origem do preview. O preview
  deve consultar a API de homologação.
- Após CI, revisão e publicação das versões correspondentes de API e
  frontend, executar o fluxo autenticado nas duas URLs com contas de
  teste autorizadas. Registrar SHA, CORS, filtro, completude e isolamento.
  A medida pontual de health não comprovou inatividade no Render.
  Registrar o cold start após inatividade confirmada na
  [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37).

## Revalidação local antes do PR

O proxy retornou HTTP 502 enquanto o backend não aceitava conexões na porta
8000. O seed e a API foram iniciados após o Firebase ficar saudável.
`GET /readyz` respondeu 200 diretamente e pelo proxy, com Firestore pronto.

Para repetir, na raiz:

```powershell
docker compose -p carbontrace-front-test -f docker-compose.yml -f compose.frontend-test.yml up -d --build backend
```

O override usa o Firebase CLI da imagem e desativa o recarregamento
automático da API no Windows. Para testar o frontend compilado no host,
execute em terminais separados, a partir da pasta `frontend`:

```powershell
npm run build
npm run preview -- --host 127.0.0.1 --port 3002 --strictPort
```

```powershell
curl.exe -f http://127.0.0.1:3002/api/readyz
$env:CARBONTRACE_E2E_URL = 'http://127.0.0.1:3002'
npx playwright test --config playwright.config.ts
```

O último cenário da suíte interrompe a API do projeto `carbontrace-front-test`
e a religa sem reiniciar o seed. O comando abaixo testa J4 na API do Docker:

```powershell
docker compose -p carbontrace-front-test -f docker-compose.yml -f compose.frontend-test.yml exec -T backend python scripts/validar_j4_emulador.py
```

O script passou com 100/100/200, total 400, regiões 200/200 e mediana 100.
Confirmou também paginação, limite máximo, filtro regional, meses distintos,
isolamento, reenvio, histórico de snapshots e fronteiras de comparação.

O Playwright aprovou J1–J3 com login no Auth Emulator, gravação e recarga,
autoria, fator original e isolamento. J4 também passou no navegador com
três unidades em duas UFs e dois meses, filtro regional, totais, mediana e
isolamento. As capturas locais ficam em `frontend/test-results`.
O terceiro cenário também aprovou a mensagem de indisponibilidade e a
recuperação após religar a API. Resultado final: 3 testes E2E aprovados.
Uma conferência direta de J1–J3 na API confirmou conflito 409, PATCH,
validação 422, desativação e preservação do histórico.

## Atualização de 30/11/2026

Branch `feat/front-dashboard-j1-j4-cp3` sincronizada com `origin/dev` em
`4d8561c`. [#34](https://github.com/AI-Lab-G5/CarbonTrace/issues/34) e
[#35](https://github.com/AI-Lab-G5/CarbonTrace/issues/35) aparecem encerradas no
GitHub. O contrato publicado e a implementação em `dev` permitiram integrar
J1–J4. A verificação abaixo usa o código entregue, além do estado das issues.

| Critério | O que entrou na branch | O que falta comprovar ou entregar |
|---|---|---|
| CA-01 | Cadastro com código e fontes esperadas, PATCH de unidade com ativação/desativação, feedback de 409 e autoria/datas dos consumos junto ao fator original. Lojas legadas sem código continuam visíveis. | Smoke público de login, recarga e histórico. O PUT atual ainda pode sobrescrever em concorrência. A consulta preventiva do frontend não torna a gravação atômica. |
| CA-02 | Consulta do agregado mais recente por competência, escolha de versão histórica, geração explícita de snapshot, totais por escopo/região/mês, região filtrada na API e páginas de 20 linhas. Ranking usa posição do servidor e comparação usa o resultado da API. | A rota de linhas aceita `regiao` e `cursor`, mas não `unidade_id`. O filtro de unidade está explicitamente limitado à página carregada. Confirmar com Backend/TL a busca por unidade em todo o snapshot, inclusive unidades não elegíveis à comparação. |
| CA-03 | Totais e mediana permanecem do snapshot inteiro quando a região ou a página muda. Trocar competência descarta requisições antigas. Valores são strings decimais formatadas com três casas e meio para o par. | Vincular a conferência publicada na versão que receber estes commits. |
| CA-04 | Coleta zero é exibida como 0 quando houve lançamento. Uma linha com zero fontes lançadas é exibida como ausente. UF `--` é pendência cadastral. Alertas e indisponibilidade usam o status devolvido pelo servidor. | O snapshot percorre lançamentos e não contém a matriz de fontes esperadas por unidade nem lista unidades completamente sem lançamentos. A UI sinaliza que a completude por fonte não está disponível. Backend precisa fornecer faltas por unidade/fonte, parcialidade e elegibilidade conforme CT-M12. |
| CA-05 | Estados de carga, vazio, erro e nova tentativa. Limites de 90 s de leitura e sonda trazidos pela dev. Testes com relógio controlado cobrem 10 s sem falha prematura e resposta depois desse prazo. | Medição após inatividade real do Render, correlacionada à versão e com tempo observado na interface. |
| CA-06 | Base de API centralizada em `VITE_API_BASE_URL`. Ambiente local usa proxy `/api`; no Hosting o bundle aponta diretamente para o Render e depende de CORS, conforme a adaptação em FinOps. | [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37) continua aberta. Validar preview autenticado e produção com J1–J4 desta revisão, CI, revisão independente e aceite PO. |

Pontos de integração: `UnidadesPage.tsx` e `useJornadas.ts` usam
`POST /v1/unidades` e `PATCH /v1/unidades/{id}`.
`DashboardPage.tsx` abre o agregado por `GET /v1/agregados` ou busca uma
versão explícita em `GET /v1/snapshots/{id}`. Consulta `/unidades` apenas
na página solicitada e usa `/comparacao` para mediana e alertas. Geração
ocorre por ação do funcionário e nunca durante uma leitura.

O endpoint público `version.json` no Firebase Hosting e `/healthz` no
Render retornaram HTTP 200 com SHA `211ab600bdd430ebc19cc0111b48d0018a4e0bee`.
O health retornou `emulador: false` em 5 s. A inatividade antes dessa
chamada não foi confirmada, então a observação não comprova cold start.
Essas URLs serviam uma revisão anterior ao trabalho desta branch.

### Validação local desta revisão

- `npm test -- --pool=vmThreads --maxWorkers=1 --testTimeout=15000`: 68 testes Vitest e 2 testes decimais aprovados. O limite ampliado do runner é local e foi usado após contenção de recursos durante o build Docker.
- `npm run lint` e `npm run build`: aprovados.
- `npm run test:ui -- --grep "dashboard exige|cadastro destaca|dashboard sintético"`: 4 cenários aprovados, incluindo redirecionamento de rota protegida, cadastro e apresentação sintética 1440 px / 390 px.
- Revisão da integração: `4dec9a0` (unidades), `979ffbd` (autoria), `6f0a963` (dashboard), `8d3a80e` (testes de navegador).

O cenário Playwright real em `frontend/e2e/real.spec.ts` prepara três unidades
em duas UFs e dois meses, gera snapshots pela interface, confere os valores
e testa acesso com a segunda empresa. Nesta execução o ensaio ficou pendente:
o Compose permaneceu recriando contêineres e o proxy local retornou 502 para
`/api/readyz`. Foi tentado Vite no host com API/Firestore no Compose. A
ferramenta bloqueou iniciar diretamente os contêineres. Os cenários
realizados no navegador com dublês validam o consumo da estrutura da API e
a interface. A confirmação com Auth e Firestore deve ser repetida quando
`/api/readyz` retornar 200 no ambiente dedicado.

### Histórico de 10/11/2026

Data: 10/11/2026. Branch: `feat/front-dashboard-j1-j4-cp3`.
Base: `dce2a46`, mesma revisão de `origin/dev` no início. Branch remota existente reutilizada.
Esta é uma entrega parcial independente. Issue não encerrada; CP2/CP3 não declarados aceitos.

## Entregue agora

- `/dashboard` protegida pela sessão existente, com retorno para login/onboarding. Mostra indisponibilidade e caminhos reais para Unidades/Consumos. Não chama `/v1/consolidado` nem mostra fixtures aos usuários.
- `components/dashboard/DashboardPanel.tsx`: componentes puros para filtros controlados, carregamento/vazio/erro/indisponibilidade, totais por escopo/região/mês, ranking, mediana, comparação e pendências. Estilo preto/verde herdado.
- `Selection`, `DashboardView`, `Comparison` e `DashboardState` são modelos LOCAIS de apresentação, não contrato HTTP aprovado. Sem cálculo de total/mediana/desvio no cliente. Valores recebidos são formatados em três casas HALF_EVEN com o utilitário decimal textual existente.
- Trocar competência limpa snapshot; trocar região limpa unidade no componente de filtro. Combinações válidas, recorte dos totais e elegibilidade dependem da especificação final. Os controles só aparecem no ensaio isolado, não na rota sem integração.
- `apiConfig.ts`: base URL centralizada, normalização de barra final e leitura/sonda com limite de 65 segundos. Escritas mantêm 15 segundos, sem retry automático. Cancelamento existente preservado. Nenhum ambiente externo alterado.
- `.env.example` explica configuração de build e diferença entre proxy local e URL Render. O Dockerfile ainda usa configuração do contexto de build; não há pipeline público pronto nem argumento Docker novo validado.
- Testes de regressão existentes preservados. Não houve nova implementação de J1 porque o contrato atual ainda não entrega código/edição/desativação/fontes esperadas/autoria/data.

## Inspeção das dependências

Consultadas por leitura na API pública do GitHub em 10/11: [#34](https://github.com/AI-Lab-G5/CarbonTrace/issues/34), [#35](https://github.com/AI-Lab-G5/CarbonTrace/issues/35) e [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37), todas abertas na consulta. Estado aberto não prova ausência de trabalho em outras branches; o código avaliado é a base acima.

`backend/app/routers/consolidado.py` recebe somente competência, varre consumos, soma por unidade e calcula mediana a cada leitura. Não entrega snapshot persistido, região, escopo filtrável, cursor ou pendências. Não foi usado como substituto da API J4. `Unidade` ainda contém id/nome/cidade/UF; consumo não fornece autoria/data. Nenhuma mudança de backend realizada.

Foram lidos o escopo fornecido, código/contratos atuais, registro de entrega J1–J3, rastreabilidade e FinOps. O PDF do Guia CP3 e o documento externo completo CT-M08/CT-M12 não foram obtidos nesta etapa; as regras aplicadas são as transcritas nas issues. Conferir os originais com PO/TL na retomada.

## Critério → resultado desta etapa

| CA | Situação | Evidência | Falta para aceite |
|---|---|---|---|
| 01 | Dependente; regressão frontend testada | Suíte existente de API/auth/jornadas; rota protegida | Operações/metadados #35, contrato #34 e J1–J3 públicos #37 |
| 02 | Apresentação parcialmente preparada | dashboard-panel.spec.tsx e dashboard.visual.spec.ts | Cliente/adaptador real, região/snapshot/escopo e cursores 20/100 #34/#35 |
| 03 | Apresentação testada; domínio não comprovado | Fixture 100/100/200, total 400, regiões 200/200, mediana 100; total preservado com só uma linha | Seed determinístico real 3 unidades/2 regiões/2 meses, frações, snapshots e isolamento #35 |
| 04 | Apresentação testada | Zero x ausência, parcial, ±50% sem alerta fornecido como status, mediana zero/menos de 3 | Regra real de domínio/eligibilidade/ranking e fonte esperada #34/#35 |
| 05 | Local parcialmente comprovado | Leitura >10s e timeout65s com relógio controlado; testes/capturas desktop e celular | Cold start real após dormir, tempo observado e fluxo público #37 |
| 06 | Configuração local preparada | Base centralizada e exemplo de variáveis | Build real com config Firebase/Render, CORS, preview de PR, produção e provas #34/#37 |

## Contrato a receber e ações de retomada

| Insumo / dúvida concreta | Dono por issue | Ação do frontend quando disponível |
|---|---|---|
| Rotas/métodos/JSON de código único, editar/desativar loja e fontes esperadas; estrutura de 409; UID/data no consumo | Backend #35, alinhamento TL #34 | Integrar formulários e metadados sem recriar histórico; testar 409, desativação e preservação dos campos |
| Contrato OpenAPI do dashboard: região (incluindo sem região), escopo, competência, snapshot, filtros e erros | TL #34 + Backend #35 | Criar DTOs reais/adaptador para DashboardView e ajustar Selection; não tratar o modelo local como contrato |
| Totais e mediana do snapshot autorizado completo, paginação20/100 e semântica de recorte | #34/#35 | Conectar filtros/página, limpar cursor, abortar consultas e descartar respostas antigas por geração/empresa; testar total independente da página |
| Snapshot imutável, momento de produção, fator/versão, origem regional preservada | #35 | Mostrar identificação/metadados; seleção consistente; recuperar após recarga e testar snapshot anterior |
| Completude, revisões válidas, unidade/fonte desativada e ranking com desempate por código | #35, decisão #34 | Mapear parcialidade/pendências/status sem calcular mediana/desvio no cliente |
| Seed determinístico com 3 lojas/2 regiões/2 meses, 400/200/200/100 e frações | #35, cenários PO #33 | Rodar E2E real; conferir números exibidos; mês/filtro/página/empresa sem vazamento |
| URL Render, projeto Spark/Auth real, domínios autorizados, CORS produção/preview e config de build | #34/#37 | Validar login/logout/onboarding e J1–J4 em pelo menos um preview e em produção; API pública sem Auth Emulator |
| PR/CI/preview publicado, deploy e smoke com versão identificada | #37 | Vincular URL, SHA, CI e data aos testes manuais curtos; revisão independente |
| Inicialização Render após dormir e prazo de espera real | #37 | Medir tempo observado; conferir espera/erro/retry sem apagar formulário; não afirmar meta Cloud Run10s |
| ADR/adaptações aprovadas, prova de exceções pelo professor e runbook rollback | TL #34, PO #33 e DevOps #37 | Vincular provas; não criar runbook fictício nem executar rollback nesta etapa |

Exemplo de pergunta pendente: qual requisição consulta o snapshot escolhido com região/unidade/escopo e cursor, e quais campos identificam o recorte do total versus o da página? Não há payload HTTP novo proposto aqui: aguardar o contrato para não inventá-lo.

## Encaixe técnico e roteiro

1. Atualizar esta branch a partir da dev preservando mudanças; conferir contratos #34/#35 entregues e decisões PO.
2. Criar camada de consulta real usando `request`/ID token, cancelamento e guarda de geração para mudanças de filtros e empresa. Não repetir escritas automaticamente.
3. Integrar as operações pendentes de J1; mostrar autoria/data reais em `ResultadoConsumo`.
4. Substituir o conteúdo de `DashboardPage` por filtros e painel ligados à API. Não importar fixtures. Confirmar recorte total/mediana, cursor padrão20/máximo100, unidade sem região e snapshot por competência.
5. Testar respostas atrasadas/invertidas, troca de empresa/logout, cursor inválido, 401/403/409/422, recarga e dados históricos. Os testes puros atuais não comprovam isolamento da API nem concorrência de consultas J4.
6. Executar seed determinístico e E2E real de J1–J4 no Compose, incluindo 400/200/200/100, frações, ±50% exatos e >50%, zero, ausência e elegibilidade insuficiente.
7. Com #37, validar preview e produção, login real, CORS e cold start após dormir; guardar tempos/URLs/SHA/CI/data. Suítes pesadas continuam locais.
8. Solicitar revisão por outra pessoa e aceite PO #33. Atualizar matriz/bugs por reteste, sem retroagir aprovação. J5 e ensaio de rollback ficam fora.

## Evidências locais e reprodução

Na pasta frontend:

```powershell
npm test
npm run lint
npm run build
npm run test:ui
```

Ensaio de componentes: `npm run dev -- --host 127.0.0.1 --port 3100` e abrir `/tests/dashboard-preview.html`. Página identificada como sintética, fora do build Vite de produção (entrada única index.html). Não é rota da aplicação publicada. Filtros exercitam estado controlado; totais são fixtures, não dados filtrados de uma API. Não publicar essa página como produto.

Capturas: `evidencias/cp3/dashboard-sintetico-1440.png` e `dashboard-sintetico-390.png`, inspecionadas visualmente. Campos/valores legíveis e sem overflow horizontal nesses tamanhos. Teste de teclado usa tabulação entre seletores; o campo month possui segmentos nativos do navegador.

Resultados finais desta etapa:
- npm test: 65 Vitest + 2 testes decimais aprovados.
- Lint e build: aprovados após correção do export da entrada isolada de teste.
- Navegador: 8 cenários existentes aprovados; 2 novos cenários sintéticos J4 aprovados após corrigir a expectativa de tabulação do campo month. Proteção da rota J4 verificada em teste adicional.
- Sonda/API: resposta de 11s aceita; aos10s mantém espera; aos65s erro recuperável; escrita15s sem retry.
- Detector mecânico da skill Impeccable nos componentes J4: nenhum achado. Não equivale a auditoria completa de acessibilidade.
- E2E Compose real não reexecutado: projeto carbontrace-front-test sem containers ativos nesta sessão. Backend/Rules não alterados. Provas antigas J1–J3 não são prova da integração nova.
- CI remoto, revisão independente, preview, produção, cold start real e aceite PO: não executados nesta etapa. Sem push/deploy/PR publicado.

Falhas intermediárias de seletor duplicado, diretório da execução Vitest, lint da página de ensaio e tabulação foram corrigidas e retestadas; não foram contadas como aprovação.

## Histórico e documentos anteriores

`entrega-j1-j3.md` conserva números e limitações da revisão antiga (13 testes e Rules ainda permissivas). A dev já contém deny-all e registros QA posteriores; este relatório não apaga o histórico nem certifica que CP2 foi aceito. A rastreabilidade antiga avalia outra revisão. Nenhuma aprovação CI/PO nova é inferida desses textos.

## Commits e proposta de PR em rascunho

- 81c90dc: rota protegida e indisponibilidade J4.
- e8cfa61: componentes de agregados/comparação e testes de apresentação.
- 3e9c1b9: URL centralizada, leitura65s e escrita15s.
- Os commits posteriores de ensaio/evidências/documentação podem ser identificados pelo log desta branch; sem ciclo de atualização do próprio hash.

Título sugerido: `feat(frontend): preparar apresentação J4 e espera de inicialização — CP3 parcial`.

Descrição sugerida: Prepara navegação protegida e componentes de dashboard com apresentação de totais/ranking/completude, mantendo a rota sem números até o contrato J4 estar entregue. Centraliza URL e amplia a espera de leitura/sondas. Testes e capturas locais anexados; dados de J4 são exclusivamente sintéticos no ensaio. A issue #36 permanece aberta: integração #34/#35 e validação pública #37 pendentes. Revisão/CI remoto e aceite PO ainda necessários. Não autoriza publicação desta etapa como J4 concluída.
