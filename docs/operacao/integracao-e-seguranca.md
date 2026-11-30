# Integração e Segurança — Revisão Técnica (CP3)

**Issue:** #34 (CA-04) · **Referências:** [backend/app/config.py](../../backend/app/config.py), [backend/app/main.py](../../backend/app/main.py), [backend/app/auth.py](../../backend/app/auth.py), [firebase/firestore.rules](../../firebase/firestore.rules), [frontend/src/apiConfig.ts](../../frontend/src/apiConfig.ts)

---

## 1. CORS restrito às origens reais

- Configurado exclusivamente pela variável de ambiente `CORS_ORIGINS` (lista separada por vírgula), sem origem fixa no código de produção.
- O parser em [backend/app/config.py](../../backend/app/config.py) normaliza barras finais e **descarta `*` (wildcard)** para evitar exposição acidental.
- Em produção (Render), `CORS_ORIGINS` deve conter apenas as origens realmente usadas:
  - `https://carbontrace-c6fd6.web.app`
  - `https://carbontrace-c6fd6.firebaseapp.com`
  - origem exata do preview quando um ambiente de homologação separado estiver ativo (ver `.github/scripts/prepare-hosting.mjs`).
- Métodos e cabeçalhos são restritos ao necessário (`GET, POST, PUT, PATCH, DELETE, OPTIONS` e `Authorization, Content-Type, Accept`), expondo `X-Request-ID` para correlação de logs.
- Validado por testes automatizados em [backend/tests/test_seguranca_cors.py](../../backend/tests/test_seguranca_cors.py).

---

## 2. URL pública da API via configuração de ambiente

- A URL pública da API **não fica espalhada** nos componentes do frontend.
- O ponto único de resolução é [frontend/src/apiConfig.ts](../../frontend/src/apiConfig.ts) (`API_BASE_URL` a partir de `import.meta.env.VITE_API_BASE_URL`, com fallback `/api` para o proxy local).
- Consumido por [frontend/src/api.ts](../../frontend/src/api.ts) e [frontend/src/components/ApiStatus.tsx](../../frontend/src/components/ApiStatus.tsx).
- No CI (`.github/scripts/prepare-hosting.mjs`), builds de produção/preview exigem `VITE_API_BASE_URL` em `https://` sem credenciais, query ou fragmento.

---

## 3. Autorização, isolamento por tenant e papel `funcionario`

- Toda rota de negócio depende de `funcionario_atual` ([backend/app/auth.py](../../backend/app/auth.py)):
  - Exige `Authorization: Bearer <id_token>` verificado pelo Firebase Admin SDK; ausência, expiração, revogação ou assinatura inválida retornam `401`.
  - Extrai `tenant_id` e `papel` exclusivamente das **custom claims** assinadas do token — nunca de parâmetro do cliente.
  - Exige `tenant_id` presente e `papel == "funcionario"`; caso contrário retorna `403`.
  - Todo dado de cliente reside sob `/tenants/{tenantId}/` (`colecao_do_tenant` em [backend/app/db.py](../../backend/app/db.py)).
- Exceções públicas e controladas:
  - `/healthz` e `/readyz`: públicas, sem dados de cliente (CA-02).
  - `/v1/onboarding/resgate` e `/v1/empresas`: exigem token válido (`claims_do_token`), usadas antes do vínculo com empresa; quem já pertence a uma empresa recebe `403` ao tentar cadastrar outra.
- Coberto por [backend/tests/test_autorizacao.py](../../backend/tests/test_autorizacao.py) e [backend/tests/test_isolamento_tenant.py](../../backend/tests/test_isolamento_tenant.py).

---

## 4. Firestore Rules `deny-all`

- [firebase/firestore.rules](../../firebase/firestore.rules) aplica `allow read, write: if false;` para `/{documento=**}`.
- O frontend nunca acessa o Firestore diretamente; toda leitura/escrita passa pela API (Admin SDK).
- Validado automaticamente no CI pelo job `deny-all` executando [qa/test_deny_all.py](../../qa/test_deny_all.py).

---

## 5. Precisão decimal

- Quantidades, fatores e emissões trafegam como **texto decimal** (nunca `float` JSON).
- No backend ([backend/app/dominio/numeros.py](../../backend/app/dominio/numeros.py), [backend/app/dominio/calculo.py](../../backend/app/dominio/calculo.py)), `float`, `bool`, `NaN` e `Infinity` são recusados; o cálculo usa `Decimal` ponta a ponta com `ROUND_HALF_EVEN` (3 casas decimais).
- No frontend ([frontend/src/utils/decimal.ts](../../frontend/src/utils/decimal.ts)), a apresentação preserva a precisão textual sem conversão binária.

---

## 6. Produção sem emuladores

- No backend: `FIRESTORE_EMULATOR_HOST` e `FIREBASE_AUTH_EMULATOR_HOST` **não** são definidos no Render. O smoke check pós-deploy no CI (`.github/workflows/ci.yml`) falha explicitamente se `GET /healthz` não devolver `"emulador": false`.
- No frontend: `.github/scripts/prepare-hosting.mjs` bloqueia o build de publicação se `VITE_AUTH_MODE !== "firebase"` ou se `VITE_FIREBASE_PROJECT_ID` começar com `demo-`.
- Não existe `AUTH_MODE` de bypass no backend (removido desde o CP2).

---

## 7. Credenciais, privilégios mínimos, Gitleaks e não declaração de WIF

- **Chave de conta de serviço (Admin SDK):** armazenada exclusivamente em **Secret File / variáveis protegidas do Render** (`GOOGLE_APPLICATION_CREDENTIALS`) e **GitHub Secrets** (`FIREBASE_SERVICE_ACCOUNT_CARBONTRACE_C6FD6`, `RENDER_DEPLOY_HOOK`). No Git existem apenas arquivos de exemplo ([backend/.env.example](../../backend/.env.example) e [frontend/.env.example](../../frontend/.env.example)) sem segredos.
- **Privilégios mínimos:** conta de serviço da API restrita ao acesso necessário ao Firestore/Auth do projeto Spark da equipe; conta de deploy do Hosting restrita à publicação do Firebase Hosting.
- **Varredura de segredos no CI:** o job `gitleaks` em [.github/workflows/ci.yml](../../.github/workflows/ci.yml) executa `gitleaks git --redact=100 --exit-code 1 --log-opts="--all"` como pré-requisito obrigatório antes de `hosting` e `render`.
- **Workload Identity Federation (WIF): NÃO implementado.** Conforme o [Plano Custo Zero](../finops/README.md) e o [ADR-011](../arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md), WIF foi substituído por chave de serviço em variável/secret protegido por restrição do plano gratuito sem faturamento no GCP. Esta substituição não é apresentada como cumprimento literal de WIF.
