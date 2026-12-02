# CI, Revisão de Código e Proteção de Branches (CP3)

**Issue:** #34 (CA-06) · **Alinhamento:** #37 (DevOps + QA) · **Workflow:** [.github/workflows/ci.yml](../../.github/workflows/ci.yml)

---

## 1. Estrutura do pipeline de CI (`.github/workflows/ci.yml`)

O workflow é disparado em:
- `push` nas branches `main` e `dev`;
- `pull_request` (qualquer PR aberto/atualizado);
- `workflow_dispatch` (execução manual).

### Jobs de verificação (pré-requisitos obrigatórios)

| Job | O que valida |
| --- | --- |
| `lint` | Normaliza e valida `docs/api/openapi.yaml` com `@redocly/cli lint`. |
| `test-backend` | `ruff check .` + `pytest -v` em `backend/`. |
| `lint-frontend` | `npm run lint` (ESLint `--max-warnings 0`) + `npm test` em `frontend/`. |
| `build-frontend` | Depende de `lint-frontend`; valida variáveis de ambiente (`prepare-hosting.mjs`), executa `npm run build`, grava `version.json` com `GITHUB_SHA` e publica artefato `frontend-dist`. |
| `deny-all` | Sobe Auth e Firestore Emulators, roda seeds e executa `pytest qa/test_deny_all.py -v`. |
| `gitleaks` | Varre todo o histórico Git em busca de segredos vazados (`--redact=100 --exit-code 1`). |

### Trilhas de publicação condicionadas aos pré-requisitos

- **`hosting` (Publicar Firebase Hosting):** só executa se **todos os 6 pré-requisitos** (`lint`, `test-backend`, `lint-frontend`, `build-frontend`, `deny-all`, `gitleaks`) passarem. Publica preview em PRs do próprio repositório e produção (`channelId: live`) em push na `main`, seguido de smoke check de `/` e `/version.json`.
- **`render` (Publicar API no Render):** só executa em push na `main` se **todos os 6 pré-requisitos** passarem. Dispara o Render Deploy Hook com `ref=$GITHUB_SHA` e executa smoke check de `/healthz` (`status === 'ok'`, `emulador === false`, `commit === GITHUB_SHA`) e `/readyz` (`status === 'pronto'`).

> **Limite do CP3:** a camada completa de gates da S8 (cobertura mínima bloqueante, varreduras DAST/SAST avançadas e ensaio formal de rollback) **não** foi antecipada como bloqueador deste checkpoint.

---

## 2. Configuração obrigatória de Branch Protection / Rulesets no GitHub

A configuração de proteção de branches vive nas configurações do repositório GitHub (`Settings → Rules → Rulesets` ou `Settings → Branches`) e deve estar **ativa** (`Enforcement status: Active`) nas branches usadas pela equipe (`main` e `dev`):

1. **Alvo:** branches `main` e `dev`.
2. **Require a pull request before merging:**
   - **Required approvals:** `1` (revisão obrigatória por outra pessoa que não o autor do PR);
   - **Dismiss stale pull request approvals when new commits are pushed:** ativado.
3. **Require status checks to pass before merging:**
   - **Require branches to be up to date before merging:** ativado;
   - **Checks obrigatórios:**
     - `lint`
     - `test-backend`
     - `lint-frontend`
     - `build-frontend`
     - `deny-all`
     - `gitleaks`
4. **Block force pushes** e **Restrict deletions:** ativados.

> **Evidência necessária para encerramento da #34/#37:** print ou export da configuração ativa do Ruleset no GitHub mostrando `Enforcement: Active`, `Required approvals: 1` e os status checks acima vinculados em `main` e `dev` (conforme apontado na pendência do CA-09 em [rastreabilidade.md](../rastreabilidade.md)).
