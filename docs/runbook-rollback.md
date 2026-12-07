# Runbook de Rollback — CarbonTrace (Firebase Hosting + Render Free)

**Issues:** #47 (CA-04), #34 (CA-07) · **ADR:** [ADR-011](arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md) · **Observabilidade:** [docs/operacao/observabilidade.md](operacao/observabilidade.md)

> **Adequação ao Plano Custo Zero:** este runbook cobre exclusivamente a operação real do CarbonTrace (**Firebase Hosting no plano Spark** + **Render Web Service no plano Free**). Não utiliza comandos de tráfego/revisão do Cloud Run.

---

## 1. Papéis e responsáveis

| Papel | Responsabilidade |
| --- | --- |
| **Execução do rollback (DevOps / Tech Lead)** | Identificar o último commit SHA saudável, reverter Frontend (Hosting) e/ou API (Render) e executar a bateria de verificação pós-volta. |
| **Apoio técnico (Backend / Frontend)** | Confirmar compatibilidade de contrato/dados com a versão anterior e validar a jornada afetada após a reversão. |
| **PO** | Comunicar o incidente/recuperação e registrar evidências no fechamento do checkpoint. |

---

## 2. Pré-requisitos (conferir antes de qualquer deploy ou ensaio)

1. **Acessos ativos:**
   - Painel do **Render** com permissão no serviço `carbontrace-api` (`https://carbontrace-api-tyn2.onrender.com`);
   - **Firebase Console** (projeto `carbontrace-c6fd6`) ou `firebase-tools` autenticado;
   - Permissão de merge/revert no repositório `AI-Lab-G5/CarbonTrace` e acesso ao histórico do **GitHub Actions** (workflow `CI`).
2. **Segredos/variáveis preservados:**
   - `RENDER_DEPLOY_HOOK` configurado nos GitHub Secrets;
   - Variáveis do Render (`FIREBASE_PROJECT_ID`, `CORS_ORIGINS`, `GOOGLE_APPLICATION_CREDENTIALS`) intactas e sem emuladores (`FIRESTORE_EMULATOR_HOST` e `FIREBASE_AUTH_EMULATOR_HOST` ausentes).
3. **Compatibilidade de dados:**
   - Snapshots (`/tenants/{tenantId}/snapshots/`) e revisões de consumo (`/consumos/{id}/revisoes/`) são imutáveis; nunca rodar migrações destrutivas no Firestore que quebrem leitura pela versão anterior.

---

## 3. Limitações reais do plano gratuito

- **Render Free (API):**
  - **Não há redirecionamento instantâneo de tráfego** entre revisões (como no Cloud Run). O rollback aciona um novo deploy/imagem do commit anterior, levando normalmente **3 a 8 minutos**.
  - **Cold start de ~45–60 s** após 15 min de inatividade: aguardar o aquecimento antes de declarar indisponibilidade.
  - **Serviço único (750 h/mês):** nunca criar uma segunda instância para teste de rollback.
- **Firebase Hosting Spark (Frontend):**
  - O histórico de releases permite rollback direto pelo Console ou CLI em poucos minutos.
  - Cache de CDN/navegador pode servir resposta antiga se não usar query string de cache-busting (`?smoke=<timestamp>`).

---

## 4. Identificação por commit SHA (versão atual vs. última saudável)

### API (Render)

```bash
curl -fsS "https://carbontrace-api-tyn2.onrender.com/healthz?smoke=$(date +%s)"
```

- Conferir o campo `"commit"` (SHA completo de `RENDER_GIT_COMMIT`).
- Para descobrir o **último SHA saudável**:
  - No GitHub Actions → workflow **CI** (branch `main`), abrir o último run verde antes do incidente e verificar o log do job **Publicar API no Render** (`Smoke da API aprovado: <SHA>`).
  - Alternativamente, no painel do Render → `carbontrace-api` → **Events**, localizar o último deploy com status **Live** anterior à falha.

### Frontend (Firebase Hosting)

```bash
curl -fsS "https://carbontrace-c6fd6.web.app/version.json?smoke=$(date +%s)"
```

- Conferir o campo `"sha"` (commit publicado).
- Localizar a release anterior saudável em **Firebase Console → Hosting → Release history** ou no último run verde do job **Publicar Firebase Hosting**.

---

## 5. Passos concretos de reversão — Frontend (Firebase Hosting)

### Opção A — Pelo Firebase Console (mais rápida)

1. Acesse **Firebase Console** → projeto `carbontrace-c6fd6` → **Hosting**.
2. Em **Release history**, identifique a release anterior saudável (conferindo data/hora e commit).
3. Clique no menu (`⋮`) da release desejada → **Rollback** e confirme.

### Opção B — Via Firebase CLI

```bash
cd firebase
firebase use carbontrace-c6fd6
# Selecione a release no historico do site original pelo Console.
# Depois de restaurar o original e verificar seu SHA, replique-o no principal:
firebase hosting:clone carbontrace-c6fd6:live carbontrace-g5:live --project carbontrace-c6fd6
```

> **Pós-reversão no Git:** após restaurar o Hosting, abrir PR com `git revert <SHA_COM_PROBLEMA>` na `main` para impedir que o próximo push republica o código defeituoso.

---

## 6. Passos concretos de reversão — API (Render Free)

### Opção A — Rollback pelo painel do Render (quando disponível no histórico)

1. Acesse o painel do Render → `carbontrace-api` → aba **Events**.
2. Localize o último deploy saudável anterior ao incidente (conferindo o commit SHA).
3. Clique em **Rollback to this deploy** (se disponível) e aguarde o status retornar para **Live**.

### Opção B — Redeploy imediato por SHA via Deploy Hook (emergência)

```bash
# Defina ROLLBACK_SHA no ambiente com o SHA aprovado. Nao imprima o hook.
node --input-type=module <<'NODE'
const url = new URL(process.env.RENDER_DEPLOY_HOOK);
url.searchParams.set('ref', process.env.ROLLBACK_SHA);
const response = await fetch(url, {method: 'POST', signal: AbortSignal.timeout(30000)});
if (!response.ok) throw new Error(`Render recusou o redeploy: HTTP ${response.status}`);
console.log('Redeploy solicitado para o SHA aprovado.');
NODE
```

Acompanhe o progresso na aba **Events** / **Logs** do Render até o status **Live** (~3–8 min). Em seguida, abra PR com `git revert <SHA_COM_PROBLEMA>` na `main`.

### Opção C — Reversão completa via Git (mantém `main` + Hosting + Render sincronizados)

```bash
git fetch origin
git switch -c rollback/revisao origin/main
git revert <SHA_COM_PROBLEMA>
git push -u origin rollback/revisao
# Abrir PR, obter revisao e CI aprovado; integrar pelo fluxo protegido.
```

O workflow `.github/workflows/ci.yml` executará os pré-requisitos (`lint`, `test-backend`, `lint-frontend`, `build-frontend`, `deny-all`, `gitleaks`, `security-audit`) e publicará a versão revertida no Firebase Hosting e no Render automaticamente com smoke integrado.

---

## 7. Comandos de verificação pós-volta (`/healthz`, `/readyz`, `version.json`)

Substitua `<SHA_SAUDAVEL>` pelo commit restaurado e execute todos os comandos abaixo:

```bash
# 1. Liveness da API, commit restaurado e ausência de emulador
curl -fsS -i "https://carbontrace-api-tyn2.onrender.com/healthz?smoke=$(date +%s)"
# Esperado: HTTP 200 | "status": "ok" | "emulador": false | "commit": "<SHA_SAUDAVEL>"

# 2. Prontidão real com o Firestore
curl -fsS -i "https://carbontrace-api-tyn2.onrender.com/readyz?smoke=$(date +%s)"
# Esperado: HTTP 200 | "status": "pronto" | "dependencia": "firestore"

# 3. Frontend acessível e na versão esperada
curl -fsS -I "https://carbontrace-c6fd6.web.app/?smoke=$(date +%s)"
# Esperado: HTTP 200
curl -fsS "https://carbontrace-c6fd6.web.app/version.json?smoke=$(date +%s)"
# Esperado: {"sha":"<SHA_SAUDAVEL>"}
```

4. **Validação funcional rápida:** abrir `https://carbontrace-c6fd6.web.app`, confirmar status `Pronta`, autenticar com conta de teste, abrir Unidades/Dashboard e conferir no Render Logs a linha JSON correspondente pelo `X-Request-ID` (sem erros 5xx nem bloqueios de CORS).

---

## 8. Registro do ensaio real de rollback (CP4 — com `@Bipelipe`)

> **Status:** executado em produção por Felipe Moreira em 07/12/2026, com orientação do Codex e comandos no computador de Felipe. Felipe confirmou que executou sozinho. A validação de Luís está pendente; não se registra sua participação ao vivo.

| Campo | Registro do ensaio |
| --- | --- |
| **Data (BRT)** | 07/12/2026; todos os horários abaixo em Brasília (UTC−03:00) |
| **Executor** | Felipe Moreira (`@Bipelipe`); orientação Codex |
| **Revisão Tech Lead** | `@pontesluis` — pendente de validação das evidências e aceite do ensaio individual |
| **SHA antes do rollback** | `6dd39332bbd4bbd260aecbd40fdd39ce31ad19f9` |
| **SHA anterior restaurado** | `dcdcd236d85c5f42c3f90a9043ba262d56634673` |
| **SHA ao encerrar** | `6dd39332bbd4bbd260aecbd40fdd39ce31ad19f9` |
| **Rollback cronometrado** | **01:14:19 → 01:17:33**, 194 s (3 min 14 s), recalculados dos valores epoch fornecidos |
| **Retorno à versão atual** | **01:18:11 → 01:20:00**, 109 s (1 min 49 s), recalculados dos valores epoch fornecidos |
| **Smokes locais** | [Antes](testes/evidencias/operacao-2026-12-07/rollback-antes.json) às 00:39:04; [restaurado](testes/evidencias/operacao-2026-12-07/rollback-restaurado.json) às 01:17:33; [retorno](testes/evidencias/operacao-2026-12-07/rollback-retorno-atual.json) às 01:19:59. Todos aprovados nos dois sites e na API |
| **Ciclo medido** | 341 s (5 min 41 s), incluindo 38 s entre as duas medições; não é medida de indisponibilidade contínua |
| **Verificação independente final** | 07/12/2026 às 01:20:46 BRT; seis respostas HTTP 200, SHA atual correto e Firestore pronto |
| **Evidências** | [Registro e limites](testes/evidencias/operacao-2026-12-07/registro-ensaio.json), [smoke independente](testes/evidencias/operacao-2026-12-07/smoke-independente-pos-ensaio.json), [relatório](testes/relatorio-56d2efa.md) |

### Sequência efetivamente executada

1. Backup privado Firestore concluído antes das alterações: **97 documentos**, arquivo `firestore-20261207T032015Z.json`, SHA256 `810185fbc3079f40cfc118c197fa45fecfd9e2828016fcc8ff6c550b70e011a7`. Horário derivado do nome: 00:20:15 BRT. A saída foi fornecida por Felipe; não se recebeu o conteúdo privado nem se recalculou o hash neste ambiente.
2. Baseline atual confirmada com `qa/smoke_publico.py --sha 6dd3933…`: ambos os sites e API aprovados.
3. Seleção da versão antiga comprovada pelo [CI verde de dcdcd236](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/47153500372). O log do job Hosting `144421710596` identifica `ece5d85e08159d61` e o smoke do mesmo SHA. O diff entre os dois commits altera somente configuração de publicação, sem mudança de backend ou modelo de dados.
4. Rollback do site original para `sites/carbontrace-c6fd6/versions/ece5d85e08159d61`, seguido de conferência de `version.json` com o SHA antigo.
5. Clone do canal live original para `carbontrace-g5:live`, concluído pela CLI 15.38.1. Avisos de consulta de habilitação da API não impediram o clone; não foi necessário ampliar permissões.
6. Rollback Render para `dcdcd23`, seguido de smoke completo aprovado. Medição informada: 194 segundos.
7. Retorno dos dois sites às versões atuais (original `1bb5faee25059e58`; principal `7efe5d82f0e54168`) e Render ao SHA `6dd3933`, seguido de smoke completo aprovado. Medição informada: 109 segundos.
8. Nova sonda somente leitura neste ambiente confirmou os dois sites e a API no SHA final previsto.

Os tempos incluem acionamentos manuais e interação com a orientação. Não são a duração da sonda, cold start ou medição automatizada do provedor. Os três JSONs e os quatro valores `.epoch` foram fornecidos por Felipe e anexados na pasta de evidências. Aritmética conferida: 194 s de rollback + 38 s de intervalo + 109 s de retorno = 341 s entre o início e o fim do ciclo. A sonda de retorno terminou em 01:19:59,997 e o comando registrou o fim do intervalo em 01:20:00. O estado HTTP não foi acompanhado continuamente; não se infere tempo de indisponibilidade a partir desses intervalos. Não houve ensaio de restauração de dados: rollback de código e backup são provas distintas.

## 9. Procedimento do ensaio CP4 com dois sites

**Procedimento executado conforme registro da seção 8.** A execução de 07/12 foi individual por Felipe; revisão/aceite de Luís permanece pendente. Em novos ensaios, combinar janela com os responsáveis e usar acesso protegido aos painéis.

1. Conferir a versao atual nos dois sites e API com:
   `python qa/smoke_publico.py --sha SHA_COMPLETO --output qa-results/antes.json`.
2. Executar o backup privado do Firestore e guardar arquivo e hash fora do Git.
   O exportador nao altera documentos; a leitura nao e transacional e deve
   ocorrer em janela sem gravacoes concorrentes para um inventario consistente.
3. Selecionar explicitamente um SHA anterior com CI verde e compatibilidade
   de dados confirmada. Registrar os dois SHAs e iniciar o cronometro antes
   do primeiro acionamento. Manter Auto-Deploy do Render desativado.
4. No historico do site `carbontrace-c6fd6`, restaurar a release escolhida.
   Conferir seu version.json. Se o site `carbontrace-g5` ainda nao possuir
   essa release no historico, usar o comando hosting:clone da secao 5 para
   publicar a mesma versao antiga no segundo site. Nao apagar nenhum site.
5. No Render, restaurar o deploy do mesmo SHA pelo painel ou pelo hook
   parametrizado da secao 6. Aguardar Live e registrar o fim do acionamento.
6. Rodar o smoke com o SHA restaurado, nos dois sites e na API. O tempo do
   smoke sozinho nao e o tempo total de recuperacao: incluir a espera de deploy.
7. Voltar a versao atual aprovada nos dois sites e no Render; repetir o smoke
   e confirmar que a aplicacao permaneceu no SHA previsto para a demo.
8. Preencher secao 8 e o relatorio formal com data BRT, participantes,
   inicio/fim, duracao, SHAs, resultados e links/capturas sem segredos.

### Backup JSON no Spark

Com credencial somente no ambiente local protegido e sem emuladores:

```bash
python qa/backup_firestore.py --project carbontrace-c6fd6 \
  --confirm-project carbontrace-c6fd6 --allow-production-read \
  --output backups/firestore-CP4.json
```

Usar `GOOGLE_APPLICATION_CREDENTIALS` apontando para o arquivo protegido;
nao colar a chave no chat ou no terminal. O script cria arquivo novo com
modo 0600, preserva tipos e subcolecoes e recusa sobrescrever backup existente.
Os diretorios backups/ e qa-results/ estao ignorados pelo Git. Esse backup
nao inclui usuarios/claims do Firebase Auth e nao substitui backup gerenciado
com recuperacao point-in-time. Exportacao nativa GCP e adaptacao Spark devem
ser alinhadas com o professor pelo PO. O hash e a contagem podem entrar no
relatorio; o conteudo do backup de producao nao deve ser publicado.

### Proveniência dos arquivos locais

Os JSONs `rollback-antes.json`, `rollback-restaurado.json` e `rollback-retorno-atual.json`, mais os quatro `.epoch`, foram transcritos da saída completa fornecida por Felipe. Todos os campos numéricos e timestamps foram preservados. A sonda independente pós-ensaio é uma execução separada. Nenhum desses artefatos contém o banco exportado ou credenciais.
