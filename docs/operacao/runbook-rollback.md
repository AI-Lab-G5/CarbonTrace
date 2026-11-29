# Runbook de Rollback — API (Render Free) e Frontend (Firebase Hosting)

**Issue:** #34 (CA-07) · **ADR relacionado:** [ADR-011](../arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md) · **Observabilidade:** [observabilidade.md](observabilidade.md)

> **Escopo do CP3:** este documento entrega o procedimento operacional de rollback adequado ao **Plano Custo Zero** (Render + Firebase Hosting). **Não** utiliza comandos de tráfego/revisão do Cloud Run. O ensaio ao vivo com relatório formal em `/docs/testes` fica planejado para a **S8 (29/11)**.

---

## 1. Papéis e responsáveis

| Papel | Responsabilidade no incidente |
| --- | --- |
| **Responsável pela execução (DevOps / Tech Lead)** | Identificar a última versão saudável, acionar o rollback no Render e/ou Firebase Hosting e executar a verificação de smoke. |
| **Apoio (Backend / Frontend)** | Confirmar se há incompatibilidade de contrato/schema antes de reverter e validar o comportamento da jornada afetada. |
| **PO** | Comunicar indisponibilidade/recuperação e registrar evidências nas issues do checkpoint. |

---

## 2. Pré-requisitos e limitações do plano gratuito (conferir antes do deploy)

1. **Acesso administrativo:**
   - Conta com acesso ao serviço `carbontrace-api` no painel do Render;
   - Conta com acesso ao projeto `carbontrace-c6fd6` no Firebase Console (ou `firebase-tools` autenticado localmente).
2. **Limitações reais do Render Free:**
   - **Sem rollback instantâneo por redirecionamento de tráfego** (diferente de revisões do Cloud Run): reverter exige acionar **Rollback to this deploy** (quando disponível no histórico do Render) ou disparar um novo build/deploy do commit anterior saudável (via Deploy Hook com `?ref=<commit_sha>` ou `git revert` na `main`), o que leva **~3 a 8 minutos**.
   - **Cold start de ~45–60 s** após 15 minutos de inatividade; aguardar o aquecimento antes de concluir falha.
   - **Serviço único (750 h/mês):** não subir segunda instância paralela para teste de rollback.
   - **Regra de compatibilidade de dados:** snapshots em `/tenants/{tenantId}/snapshots/` são imutáveis e versionados; evitar deploys que removam campos exigidos pela versão anterior.
3. **Limitações do Firebase Hosting Spark:**
   - O histórico de releases permite rollback direto pelo Console (ou `firebase hosting:rollback`), propagando em poucos minutos;
   - Atenção ao cache do navegador/CDN: validar sempre com query string de cache-busting (`?smoke=<timestamp>`).

---

## 3. Como identificar a versão/commit atual e a versão anterior saudável

### API (Render)

1. Consultar o commit em execução na API:
   ```bash
   curl -fsS https://carbontrace-api-tyn2.onrender.com/healthz
   ```
   O campo `"commit"` exibe o SHA publicado (`RENDER_GIT_COMMIT`).
2. Localizar o último commit saudável:
   - No GitHub Actions (workflow **CI** na branch `main`), identificar o último run verde cujo job **Publicar API no Render** terminou com `Smoke da API aprovado: <SHA>`.
   - Ou no painel do Render → `carbontrace-api` → aba **Events**, identificar o último deploy com status **Live** anterior à falha.

### Frontend (Firebase Hosting)

1. Consultar o commit em execução no Hosting:
   ```bash
   curl -fsS "https://carbontrace-c6fd6.web.app/version.json?smoke=$(date +%s)"
   ```
   O campo `"sha"` exibe o commit publicado.
2. Localizar a release anterior saudável no Firebase Console → **Hosting** → **Release history** (ou no último run verde do job **Publicar Firebase Hosting**).

---

## 4. Procedimento de rollback — API no Render

### Opção A — Rollback pelo painel do Render (mais rápida quando a imagem/deploy anterior está disponível)

1. Acesse o painel do Render → serviço `carbontrace-api` → aba **Events**.
2. Localize o último deploy saudável anterior ao incidente (conferindo o SHA do commit).
3. Clique em **Rollback to this deploy** (se disponível no plano/histórico da conta) e aguarde o status voltar para **Live**.

### Opção B — Redeploy do commit anterior saudável (quando o botão de rollback não estiver disponível no plano Free)

1. **Via Git (recomendado para manter `main` alinhada com produção):**
   ```bash
   git checkout main
   git pull origin main
   git revert <SHA_COM_PROBLEMA>
   git push origin main
   ```
   O workflow de CI rodará os pré-requisitos (`lint`, `test-backend`, `lint-frontend`, `build-frontend`, `deny-all`, `gitleaks`) e publicará a API revertida no Render automaticamente.
2. **Emergência via Deploy Hook (se precisar restaurar imediatamente um SHA específico antes do revert no Git):**
   ```bash
   curl -fsS -X POST "${RENDER_DEPLOY_HOOK}?ref=<SHA_SAUDAVEL>"
   ```
   > **Importante:** após estabilizar com Deploy Hook manual, abrir PR de `git revert` na `main` para evitar que o próximo push republica o código defeituoso.

---

## 5. Procedimento de rollback — Frontend no Firebase Hosting

### Opção A — Pelo Firebase Console (histórico do Hosting)

1. Acesse **Firebase Console** → projeto `carbontrace-c6fd6` → **Hosting**.
2. Em **Release history**, localize a release anterior saudável.
3. Clique no menu (`⋮`) da release desejada → **Rollback** e confirme.

### Opção B — Via Firebase CLI

```bash
cd firebase
firebase use carbontrace-c6fd6
firebase hosting:rollback
```

> **Importante:** após estabilizar pelo histórico do Hosting, abrir PR de `git revert` na `main` para manter o repositório sincronizado com a versão em produção.

---

## 6. Verificação pós-rollback (Health e Smoke)

Executar os comandos abaixo imediatamente após o rollback (substituindo `<SHA_ESPERADO>` pelo commit restaurado):

```bash
# 1. Liveness da API + conferência do commit e ausência de emulador
curl -fsS -i "https://carbontrace-api-tyn2.onrender.com/healthz?smoke=$(date +%s)"
# Esperado: HTTP 200, "status": "ok", "emulador": false, "commit": "<SHA_ESPERADO>"

# 2. Prontidão real com o Firestore
curl -fsS -i "https://carbontrace-api-tyn2.onrender.com/readyz?smoke=$(date +%s)"
# Esperado: HTTP 200, "status": "pronto", "dependencia": "firestore"

# 3. Frontend acessível e na versão esperada
curl -fsS -I "https://carbontrace-c6fd6.web.app/?smoke=$(date +%s)"
# Esperado: HTTP 200
curl -fsS "https://carbontrace-c6fd6.web.app/version.json?smoke=$(date +%s)"
# Esperado: {"sha":"<SHA_ESPERADO>"}
```

4. **Smoke funcional rápido:** abrir `https://carbontrace-c6fd6.web.app`, verificar painel de status da API (`Pronta`), fazer login com conta de teste e confirmar carregamento de unidades/consumos sem erros de CORS ou 5xx (conferindo `X-Request-ID` nos logs do Render conforme [observabilidade.md](observabilidade.md)).

---

## 7. Pós-incidente

- Registrar data/hora, SHA revertido, SHA restaurado, `requestId` de erro e causa raiz na issue de acompanhamento.
- Não declarar o rollback "ensaiado em produção" neste checkpoint: o ensaio ao vivo controlado está programado para a **S8 (29/11)**.
