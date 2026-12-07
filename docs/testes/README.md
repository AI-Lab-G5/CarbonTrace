# Conferência das Metas de Qualidade — Checkpoint 4 (CA-05)

**Issue:** #47 (CA-05) · **Responsável pela auditoria:** `@pontesluis` (Tech Lead) · **Parceria de execução:** `@Bipelipe` (DevOps/QA)

Este guia consolida a conferência das metas de qualidade exigidas pelo Guia do CP4 e serve de referência para o preenchimento e validação do relatório formal em **`docs/testes/relatorio-<sha>.md`** após o merge final do CP4 na `main`.

Rodada da issue #50: [relatório candidato 56d2efa](relatorio-56d2efa.md), com JUnit, cobertura, k6, CSV/PDF, retestes e pendências explícitas. A tabela abaixo é uma pré-auditoria histórica e não substitui os resultados e limites desse relatório.

---

## 1. Matriz de metas do CP4 (pré-auditoria Tech Lead)

| Meta do CP4 | Alvo | Situação atual | Evidência / Pendência |
| --- | --- | --- | --- |
| **Cobertura — Domínio (`backend/app/dominio`)** | ≥ 80% | **Atendida (99,1%)** | `pytest --cov=app --cov-report=term` → 339/342 linhas cobertas (`591 passed`). |
| **Cobertura — Global (`backend/app`)** | ≥ 60% | **Atendida (95%)** | `pytest --cov=app --cov-report=term` → 1535/1613 linhas cobertas (`591 passed`). |
| **Segurança — 100% rotas autenticadas e isoladas** | 100% | **Atendida (100%)** | `test_autorizacao.py` (`test_toda_rota_da_aplicacao_esta_declarada`) + `test_isolamento_tenant.py` (incluindo J1 `PATCH`, J2/J3 revisões, J4 snapshots e J5 CSV/PDF). |
| **Contrato OpenAPI v0.4.0** | Válido e sincronizado | **Atendida** | `scripts/generate_openapi.py` → `scripts/patch_openapi.py` → `@redocly/cli lint docs/api/openapi.yaml` (exit code `0`). |
| **Observabilidade (`/healthz`, `/readyz`, logs JSON, monitor)** | Ativa | **Código/docs prontos; print do monitor pendente** | `test_health.py` e `test_observabilidade.py` verdes; `docs/operacao/observabilidade.md`; anexar evidência do monitor externo (ex.: UptimeRobot) e log JSON real do Render em `relatorio-<sha>.md`. |
| **Rollback operacional (ensaio cronometrado)** | Runbook + ensaio real | **Runbook pronto; ensaio ao vivo pendente** | `docs/runbook-rollback.md` publicado; preencher seção 8 com data, SHAs e tempo cronometrado após ensaio com `@Bipelipe`. |
| **Smoke 100% em produção** | 100% | **Pendente SHA final em `main`** | Coletar run verde do CI (`hosting` + `render`) + validação J1–J5 no ambiente publicado. |
| **Latência p95 (leitura/escrita) + Cold start** | Medido e documentado | **Pendente SHA final em `main`** | Registrar p95 aquecido (leitura e escrita) e tempo real de cold start após 15 min no Render Free em `relatorio-<sha>.md`. |
| **Vulnerabilidades (CVEs altas/críticas)** | 0 altas / 0 críticas | **Pendente varredura no SHA final** | Executar `pip-audit` (backend) e `npm audit --omit=dev` (frontend) + `gitleaks` no CI e anexar saída em `relatorio-<sha>.md`. |
| **Lighthouse (Frontend publicado)** | ≥ 90 | **Pendente SHA final em `main`** | Executar Lighthouse na URL publicada (`https://carbontrace-c6fd6.web.app`) e anexar pontuações/print em `relatorio-<sha>.md`. |

---

## 2. Comandos de auditoria para gerar `docs/testes/relatorio-<sha>.md`

```bash
# 1. Cobertura backend (domínio >= 80%, global >= 60%)
cd backend
pytest --cov=app --cov-report=term-missing -v

# 2. Lint backend e OpenAPI
ruff check .
cd ..
PYTHONPATH=backend python scripts/generate_openapi.py
python scripts/patch_openapi.py
npx --yes @redocly/cli lint docs/api/openapi.yaml

# 3. Frontend lint, testes e build
cd frontend
npm run lint
npm test
npm run build

# 4. Auditoria de dependências (CVEs altas/críticas = 0)
npm audit --omit=dev
# No backend (com pip-audit instalado):
# pip-audit -r backend/requirements.txt
```

---

## 3. Regra de aceite do relatório formal

- O arquivo final deve ser salvo como **`docs/testes/relatorio-<sha>.md`**, onde `<sha>` é o hash curto do commit publicado na `main` avaliado.
- Nenhum item pendente pode ser marcado como aprovado sem evidência reproduzível (comando, saída, print ou link de run do GitHub Actions).
