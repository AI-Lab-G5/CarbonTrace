# ADR-011 — Substituições do Plano Custo Zero e Operação no Render

**Status:** Aceito (com pendência de evidência formal do professor vinculada em #33/#34) · **Data:** 2026-11-14 · **Autor:** Tech Lead (#34)

---

## Contexto

O *Checkpoint 3 — Guia para os POs* descreve a arquitetura padrão em GCP com Cloud Run, rewrite `/api/**` no Firebase Hosting, Workload Identity Federation (WIF), Secret Manager, Artifact Registry e Cloud Monitoring.

Porém, conforme registrado em [docs/finops/README.md](../../finops/README.md), o *Plano Custo Zero — sem o voucher do GCP* (14/10/2026) proíbe o cadastro de cartão ou conta de faturamento. A conta de faturamento anterior da equipe foi encerrada em 02/11/2026 com gastos de R$ 0.

---

## Decisão

Manter a publicação do CarbonTrace estritamente em **custo zero**, sem cartão e sem recursos pagos no GCP, adotando as seguintes substituições (explicitamente documentadas como adaptações, **nunca** como cumprimento literal dos requisitos GCP):

| Requisito do guia geral | Substituição adotada no CarbonTrace | Justificativa | Limitações reais |
| --- | --- | --- | --- |
| Cloud Run + Artifact Registry | **Render Web Service (plano Free)** — serviço único (`carbontrace-api`) a partir de `backend/Dockerfile` | Não exige cartão nem conta de faturamento GCP. | 750 h/mês no workspace (apenas 1 serviço); instância dorme após 15 min de inatividade (cold start ~45–60 s); sem tráfego percentual/revisões do Cloud Run. |
| Rewrite `/api/**` (mesma origem no Hosting) | **CORS restrito** (`CORS_ORIGINS`) no FastAPI + `VITE_API_BASE_URL` no build do frontend | Firebase Hosting no plano Spark não faz proxy/rewrite para Cloud Run nem para host externo arbitrário sem Blaze. | Requisições cross-origin exigem `CORS_ORIGINS` alinhado com produção/previews e `expose_headers: ["X-Request-ID"]`. |
| Workload Identity Federation (WIF) | **Chave de conta de serviço** em Secret File / variáveis protegidas do Render e GitHub Secrets | WIF com deploy automatizado para Cloud Run não se aplica sem os recursos GCP correspondentes. | Exige rotação manual se comprometida; mitigado com privilégios mínimos e varredura `gitleaks` obrigatória no CI. **WIF não está implementado.** |
| Secret Manager | **Render Environment / Secret Files + GitHub Secrets** | Evita ativar APIs pagas/faturamento no GCP. | Sem versionamento automático de segredos como no Secret Manager. |
| Cloud Logging / Monitoring | **Logs JSON em stdout no Render + sondas `/healthz` e `/readyz`** (e UptimeRobot externo opcional, sem cartão) | Coleta nativa pelo Render sem faturamento GCP. | Retenção curta de logs no plano Free do Render; exige captura de evidências durante demos/incidentes. |
| Firebase Hosting / Auth / Firestore | **Mantidos no plano Spark** (projeto `carbontrace-c6fd6`) | Cobertos integralmente sem faturamento. | Cotas diárias rígidas (50 mil leituras / 20 mil escritas no Firestore; 360 MB/dia no Hosting). |

---

## Configuração reproduzível do Render (sem segredos no Git)

- **Tipo:** Web Service (Free), runtime **Docker**.
- **Repositório:** `AI-Lab-G5/CarbonTrace`, branch `main` (auto-deploy desabilitado; disparo controlado via **Deploy Hook** no CI após aprovação de todos os pré-requisitos).
- **Root Directory:** `backend` · **Dockerfile Path:** `backend/Dockerfile`.
- **Health Check Path:** `/healthz`.
- **Variáveis de ambiente (definidas no painel do Render, nunca no Git):**
  - `FIREBASE_PROJECT_ID=carbontrace-c6fd6`
  - `CORS_ORIGINS=https://carbontrace-c6fd6.web.app,https://carbontrace-c6fd6.firebaseapp.com,https://carbontrace-c6fd6--homolog-z6ab9hpt.web.app`
  - `GOOGLE_APPLICATION_CREDENTIALS=/etc/secrets/firebase-admin.json` (Secret File protegido no Render com credencial de privilégio mínimo)
  - `FIRESTORE_EMULATOR_HOST` e `FIREBASE_AUTH_EMULATOR_HOST`: **ausentes** (verificado pelo smoke `emulador === false`).
- **Disparo pelo CI:** `POST $RENDER_DEPLOY_HOOK?ref=$GITHUB_SHA` no job `render` de [.github/workflows/ci.yml](../../../.github/workflows/ci.yml).

---

## Configuração versionada no Git

- [firebase/firebase.json](../../../firebase/firebase.json)
- [firebase/firestore.rules](../../../firebase/firestore.rules) (deny-all)
- [firebase/firestore.indexes.json](../../../firebase/firestore.indexes.json) (sem índices compostos adicionais no CP3)
- [.github/workflows/ci.yml](../../../.github/workflows/ci.yml)
- [backend/Dockerfile](../../../backend/Dockerfile), [backend/.env.example](../../../backend/.env.example), [frontend/.env.example](../../../frontend/.env.example)

---

## Evidência de aprovação das exceções

> **Pendência aberta:** a evidência formal de aprovação das exceções do Plano Custo Zero pelo professor (junto ao PO) deve permanecer vinculada nas issues **#33** e **#34**. Enquanto não houver link/print dessa aprovação formal, o item permanece registrado como pendência aberta e não como exceção tacitamente encerrada.

## Complemento — preview com infraestrutura compartilhada

Proposta técnica de Luis para manter um projeto Firebase e um serviço
Render: publicar o frontend dos PRs no canal fixo `homolog`, utilizando
as mesmas configurações públicas Firebase e a API de produção.
A implementação e as evidências passam por revisão no PR correspondente.

- O canal oferece outra versão do frontend; Auth, Firestore e API são
  compartilhados com produção. Não há isolamento físico de dados.
- A API disponível no preview é a versão publicada na main; alterações
  de backend do PR são verificadas localmente e pelo CI.
- Utilizar conta ligada a uma empresa dedicada a testes, sem dados reais.
  CORS não restringe uma conta a essa empresa; o vínculo e as permissões
  continuam sendo verificados pela autorização da API.
- Nenhuma credencial Admin é incluída no bundle do frontend.
- O build exige configuração completa e valida o compartilhamento com o
  projeto/API definidos no workflow; configuração inválida falha no CI.
- Publicações do canal usam uma fila única. O último deploy substitui
  o anterior; o link é compartilhado entre os PRs. Conferir `version.json`
  e registrar o SHA antes dos testes; o canal expira após sete dias
  sem renovação por deploy.
- Após a primeira publicação, registrar o hostname exato do canal em
  Firebase Auth > Authorized domains, sem protocolo ou caminho.
- Acrescentar a origem HTTPS exata do canal ao `CORS_ORIGINS` do Render,
  preservando as origens existentes. Não usar curingas nessa lista.
- Validar login, consulta e gravação com a conta dedicada e conferir
  o preflight com `Idempotency-Key`, registrando PR, CI, URL e SHA.
- A validação funcional do preview do PR #66 foi concluída: preflight 200,
  novo login, cadastro, consumo, persistência e dashboard. Evidências no
  [relatório do CP3](../../relatorio-testes-v1.md). A implementação
  aguarda revisão e integração do PR. O vínculo da aprovação do
  professor em #33/#34 permanece pendente.
