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
firebase hosting:rollback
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
curl -fsS -X POST "${RENDER_DEPLOY_HOOK}?ref=<SHA_SAUDAVEL>"
```

Acompanhe o progresso na aba **Events** / **Logs** do Render até o status **Live** (~3–8 min). Em seguida, abra PR com `git revert <SHA_COM_PROBLEMA>` na `main`.

### Opção C — Reversão completa via Git (mantém `main` + Hosting + Render sincronizados)

```bash
git checkout main
git pull origin main
git revert <SHA_COM_PROBLEMA>
git push origin main
```

O workflow `.github/workflows/ci.yml` executará os 6 pré-requisitos (`lint`, `test-backend`, `lint-frontend`, `build-frontend`, `deny-all`, `gitleaks`) e publicará a versão revertida no Firebase Hosting e no Render automaticamente com smoke integrado.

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

> **Status:** _A preencher imediatamente após a execução ao vivo controlada com `@Bipelipe` (não registrar tempos estimados como ensaio executado)._

| Campo | Registro do ensaio |
| --- | --- |
| **Data e hora (BRT)** | _Pendente — preencher no ensaio com `@Bipelipe`_ |
| **Responsáveis** | `@pontesluis` (Tech Lead) + `@Bipelipe` (DevOps/QA) |
| **Commit SHA antes do rollback** | _Pendente_ |
| **Commit SHA restaurado** | _Pendente_ |
| **Início do acionamento (Hosting / Render)** | _Pendente_ |
| **Fim da verificação pós-volta (`/healthz`, `/readyz`, `version.json`)** | _Pendente_ |
| **Tempo total cronometrado** | _Pendente_ |
| **Evidências (prints / logs / links de run CI)** | _Pendente — vincular também em `/docs/testes/relatorio-<sha>.md`_ |
