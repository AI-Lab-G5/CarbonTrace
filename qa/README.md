# QA reproduzível — issue #50

Use Python 3.12 e Node 24. Execute na raiz do repositório.

```bash
python3 -m venv .venv-qa
.venv-qa/bin/pip install -r backend/requirements-qa.txt
mkdir -p qa-results
(cd backend && COVERAGE_FILE=../qa-results/.coverage ../.venv-qa/bin/pytest --cov=app --cov-report=xml:../qa-results/coverage.xml --cov-report=term-missing --junitxml=../qa-results/junit-backend.xml --cov-fail-under=60)
.venv-qa/bin/python qa/check_coverage.py qa-results/coverage.xml --minimum 80
.venv-qa/bin/pytest qa/test_check_coverage.py qa/test_backup_firestore.py -q
.venv-qa/bin/pip-audit -r backend/requirements.txt --format json --output qa-results/pip-audit.json
(cd frontend && npm ci && npm audit --audit-level=high && npm run lint && npm test && npm run build)
```

O CI guarda JUnit, XML de cobertura e auditorias mesmo quando um teste falha. O gate Python é deliberadamente mais restritivo: qualquer vulnerabilidade conhecida falha, sem lista de exceções implícita. O gate npm inclui dependências de desenvolvimento e falha a partir de severidade alta. Ambos os deploys dependem de `security-audit`, além dos demais jobs de qualidade. Proteções de branch devem manter os checks obrigatórios; alterações no workflow não alteram as regras do GitHub automaticamente.

## Emuladores, carga e E2E

Suba os serviços `firebase-emulator`, `seed` e `backend` do Compose. Nunca aponte os testes de carga para a nuvem. O script k6 rejeita API remota e projeto não demonstrativo. Todos os usuários e unidades são sintéticos.

```bash
docker compose up -d --build firebase-emulator backend
docker compose run --rm seed
FIREBASE_PROJECT_ID=demo-carbontrace FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 .venv-qa/bin/python qa/k6/preparar.py
COMPOSE_NETWORK=carbontrace_default docker compose -f qa/k6/compose.yml run --rm k6
```

Ajuste `COMPOSE_NETWORK` ao nome do projeto Compose. As portas padrão são 8000/8080/9099. Para portas remapeadas, ajuste as variáveis dos emuladores; k6 continua usando `http://backend:8000` na rede interna. Gere uma nova fixture antes de cada rodada: ela fornece um tenant exclusivo e evita conflito com unidades da rodada anterior. `qa-results/k6-input.json` contém token; nunca publique esse arquivo. `k6-summary.json` contém apenas métricas agregadas publicáveis. Veja [cenário](k6/README.md).

Os E2E existentes ficam em `frontend/e2e/real.spec.ts` e `ui.spec.ts`. A suíte real usa Compose por padrão, cria dados próprios e testa a interrupção/recuperação do backend local. As exportações CSV/PDF são guardadas em `testInfo.outputPath`, para inspeção e anexação ao relatório. Configure o frontend para Auth Emulator, API via proxy e projeto `demo-carbontrace`; não use contas de produção.

## Operação pública e backup

```bash
python3 qa/smoke_publico.py --sha SHA_COMPLETO_PUBLICADO --output qa-results/smoke-publico.json
```

O smoke verifica os dois sites, `version.json`, `/healthz` e `/readyz`, sem login e sem escrita. Não mede cold start nem tempo de recuperação de rollback. Para isso siga o cronômetro e o registro do [runbook](../docs/runbook-rollback.md).

O backup `qa/backup_firestore.py` é somente leitura, exige confirmação de projeto e cria um arquivo novo com permissão 0600. Backup de nuvem exige também `--allow-production-read`. Não inclui Firebase Auth e não é uma captura transacional: reduza escritas durante a coleta. `decode` permite inspecionar os tipos exportados; este PR não executa restauração de dados em produção. Guarde o JSON fora do repositório; publique somente data, contagem, hash e confirmação dos responsáveis.

A execução real individual de Felipe em 07/12 está registrada no runbook. Não marque CA-05 como integralmente concluída até coletar os arquivos locais do ensaio e registrar a validação de Luís e o alinhamento da adaptação com Thomas/professor.
