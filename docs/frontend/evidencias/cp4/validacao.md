# Validação do frontend CP4

## Ambiente

Execução local no Windows com Node 24, Chromium do Playwright, FastAPI e emuladores do Firebase Auth e Firestore. O frontend foi executado a partir da branch de entrega, com proxy Vite em `http://127.0.0.1:3200`. O checkout independente do backend estava em `6c293d6` de `origin/feat/cp4-pr2-revisoes`, com o contrato OpenAPI v0.4.0. O FastAPI respondeu em `127.0.0.1:18000`, o Auth Emulator em `127.0.0.1:19099` e o Firestore Emulator em `127.0.0.1:18080`.

## Critérios de aceite

| Critério | Exercício com a API real | Exercício com API simulada |
| --- | --- | --- |
| CA-01 · J4 | Autenticação, criação e leitura de snapshots, totais, macrorregiões, ranking, mediana, alertas acima de 50% e ausência de alerta em ±50%, pendências, filtro de unidade e restauração após recarga. | Cursor, limites de 20 e 100, invariância do total, comparação indisponível, valor zero e resposta tardia. |
| CA-02 · J1 | Cadastro de unidade com código e fonte esperada e desativação confirmada com PATCH. | Edição de fontes, código duplicado com HTTP 409, unidade inativa com histórico acessível e bloqueio de nova coleta. |
| CA-03 · J2 e J3 | Criação com autoria, consulta, recálculo, histórico, correção, cancelamento e isolamento entre tenants. | UUID preservado na tentativa de reenvio e trocado em nova submissão, recuperação de conflito concorrente e validação de campos. |
| CA-04 · J5 | Downloads CSV e PDF do snapshot selecionado. Os testes conferem o ID dentro do CSV e a assinatura binária do PDF. | Bearer token, erro HTTP 503, nova tentativa e preservação da seleção e dos filtros. |
| CA-05 · QA | Login real via Auth Emulator nas três rotas protegidas durante a auditoria e integração. | Foco e Escape no modal, recuperação de consultas, estado de carregamento com latência simulada e comparação visual em desktop e celular. |

As referências visuais do Playwright estão em [desktop](../../../../frontend/e2e/__screenshots__/dashboard-cp4-desktop.png) e [celular](../../../../frontend/e2e/__screenshots__/dashboard-cp4-mobile.png). O teste usa dados fixos e compara a renderização da rota autenticada após os downloads.

O Docker Desktop retornou HTTP 500 pelo socket do engine. O backend e os emuladores rodaram diretamente no Windows. O caso opcional que derruba o serviço via Compose foi pulado nessa execução. A tela de indisponibilidade e a nova tentativa foram exercitadas com HTTP 503 simulado no navegador.

Versões históricas do CP3 que gravaram a UF em vez da macrorregião continuam disponíveis sem filtro regional. No backend v0.4.0, `GET /v1/snapshots/{id}/unidades?regiao=UF` traduz a UF para a macrorregião antes da busca, o que pode retornar uma página vazia nesses snapshots históricos. Os novos snapshots gravam a macrorregião e passaram no teste desse filtro.

## Resultados da suíte

- Lint e build concluídos com sucesso.
- Vitest com 74 testes aprovados. O comando também executou 2 testes de decimal com o Node.
- Playwright com 13 testes aprovados com dados simulados e 2 cenários aprovados contra o backend real cobrindo J1 a J5.

## Comandos

Na pasta `frontend`, com as dependências do lockfile e o Chromium instalado:

```sh
npm run lint
npm run build
npm test -- --maxWorkers=2
npm run test:ui
npx playwright test --config playwright.config.ts --output test-results/cp4-real
```

Use o Compose de teste do checkout do backend v0.4.0 ou inicie os emuladores e o FastAPI localmente. Confira `/readyz`, execute os scripts `backend/scripts/seed.py` e `backend/scripts/seed_contas.py` em modo emulador e inicie o Vite com `VITE_AUTH_MODE=emulator`, `VITE_AUTH_EMULATOR_URL` e `VITE_PROXY_TARGET` apontando para os serviços locais. O Playwright real aceita `CARBONTRACE_E2E_URL`, `CARBONTRACE_E2E_AUTH_URL` e `CARBONTRACE_E2E_BACKEND_ROOT`. Para execução direta, forneça o Python 3.12 do backend em `CARBONTRACE_E2E_NATIVE_PYTHON` e configure as variáveis de emulador usadas pelo backend.

## Lighthouse

A auditoria usa Lighthouse 13.0.1 e o perfil móvel padrão, com uma nova sessão Chromium. O script abre a página inicial e o login como visitante. Em seguida autentica uma conta do emulador, confere o H1 e o caminho da página e valida novamente o caminho final no relatório. O dashboard é auditado com um snapshot já gerado. Os JSONs registram a categoria Acessibilidade, as condições e os resultados de cada verificação.

Instale Lighthouse 13.0.1 em um diretório temporário. Defina `CARBONTRACE_LIGHTHOUSE_CLI` com o caminho absoluto para `node_modules/lighthouse/cli/index.js` e informe `CARBONTRACE_E2E_URL`. Use `CARBONTRACE_AUDIT_EMAIL` e `CARBONTRACE_AUDIT_PASSWORD` para uma conta do Auth Emulator com acesso a um snapshot na competência de `CARBONTRACE_AUDIT_MONTH`.

```sh
node scripts/audit-cp4.mjs
```

Os relatórios ficam em `docs/frontend/evidencias/cp4/lighthouse/`. O script verifica que nenhum JSON contém a conta auditada, a senha ou um JWT.

| Rota | Acessibilidade | Sessão | Relatório |
| --- | ---: | --- | --- |
| `/` | 100/100 | Visitante | [inicio.json](lighthouse/inicio.json) |
| `/entrar` | 100/100 | Visitante | [entrar.json](lighthouse/entrar.json) |
| `/unidades` | 100/100 | Autenticada | [unidades.json](lighthouse/unidades.json) |
| `/consumos` | 100/100 | Autenticada | [consumos.json](lighthouse/consumos.json) |
| `/dashboard` | 100/100 | Autenticada | [dashboard.json](lighthouse/dashboard.json) |
