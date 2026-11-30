<p align="center"><img src="frontend/public/favicon.svg" width="64" alt=""></p>
<h1 align="center">CarbonTrace</h1>
<p align="center">Inventário de emissões para redes de varejo e franquias</p>
<p align="center">
  <a href="https://github.com/AI-Lab-G5/CarbonTrace/actions/workflows/ci.yml"><img src="https://github.com/AI-Lab-G5/CarbonTrace/actions/workflows/ci.yml/badge.svg" alt="Integração contínua"></a>
  <a href="https://github.com/AI-Lab-G5/documentacao"><img src="https://img.shields.io/badge/Documentação-MVP-176447" alt="Documentação do MVP"></a>
  <img src="https://img.shields.io/badge/AI%20Lab%20Makers-G5-263D39" alt="AI Lab Makers, grupo G5">
</p>
<p align="center"><a href="#o-produto">Produto</a> · <a href="#tecnologias">Tecnologias</a> · <a href="#desenvolvimento-local">Execução local</a></p>

<img src="docs/readme/inicio.png" alt="Página inicial do CarbonTrace em um navegador desktop" width="100%">

## O produto

O CarbonTrace ajuda a equipe de uma rede a responder uma pergunta mensal: **quanto cada loja emitiu e de onde veio esse número?** O inventário reúne os consumos de eletricidade, diesel, gasolina e GLP por unidade e competência. Cada cálculo associa a quantidade informada à versão do fator de emissão usado.

<details>
<summary>Ver a tela de entrada no celular</summary>
<p align="center"><img src="docs/readme/entrada.png" width="280" alt="Tela Entrar no CarbonTrace em um celular"></p>
</details>

## Tecnologias

![React](https://img.shields.io/badge/React-183444?logo=react) ![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white) ![Vite](https://img.shields.io/badge/Vite-6245B5?logo=vite&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-007E70?logo=fastapi&logoColor=white) ![Firebase](https://img.shields.io/badge/Firebase-923900?logo=firebase&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-145892?logo=docker&logoColor=white)

| Camada | Implementação |
| --- | --- |
| [Interface](frontend/) | React e TypeScript com Vite. Nginx serve a aplicação no contêiner. |
| [API](backend/) | FastAPI com Python 3.12. |
| [Serviços locais](emulator/) | Emuladores de Firebase Authentication e Cloud Firestore, com [configuração versionada](firebase/). |

## Desenvolvimento local

### Rodar via Docker Compose (recomendado)

Pela raiz do repositório:

```bash
# 1. Garanta que o arquivo de variáveis do backend existe
cp backend/.env.example backend/.env

# 2. Suba todos os serviços (emuladores, backend e frontend)
docker compose up --build
```

Acesse:
- **Frontend:** [http://localhost:3000](http://localhost:3000)
- **Backend API:** [http://localhost:8000](http://localhost:8000)
- **Documentação da API:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Firebase Emulator Suite:** [http://localhost:4000](http://localhost:4000)

#### Contas de demonstração

O serviço `seed` roda uma vez a cada `up` e deixa o emulador pronto para uso:
fatores, unidades de exemplo das duas empresas e **duas contas de login**. Sem
ele o ambiente sobe, mas não existe usuário para entrar.

| E-mail | Senha | Empresa |
| --- | --- | --- |
| `demo-a@carbontrace.local` | `carbontrace-demo` | empresa-a |
| `demo-b@carbontrace.local` | `carbontrace-demo` | empresa-b |

São dados sintéticos, restritos ao emulador: os dois scripts de seed recusam
rodar sem `FIRESTORE_EMULATOR_HOST` / `FIREBASE_AUTH_EMULATOR_HOST`, então não
há caminho para criar estas contas na nuvem. As duas empresas existem de
propósito — com uma só, o isolamento entre tenants nunca seria exercitado.

Para rodar os seeds isoladamente (com o emulador no ar):

```bash
cd backend
FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 python scripts/seed.py
FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 python scripts/seed_contas.py


```make
# Roda os seeds no container do backend (exige o emulador no ar).
seed:
	docker compose run --rm seed

O Nginx no container do frontend atua como proxy reverso para `/api/*`, encaminhando as requisições internamente para o serviço `backend:8000` sem problemas de CORS ou URLs hardcoded no cliente.

### Rodar Localmente em Desenvolvimento

Para rodar o frontend no ambiente de desenvolvimento local usando o Vite:

```bash
cd frontend

# 1. Instalar dependências
npm install

# 2. (Opcional) Configurar variáveis de ambiente
cp .env.example .env

# 3. Iniciar o servidor de desenvolvimento
npm run dev
```

O Vite subirá em [http://localhost:3000](http://localhost:3000) com proxy reverso transparente configurado para redirecionar chamadas de `/api` para `http://localhost:8000`.

### Lint e Build

No diretório `frontend/`:

```bash
# Verificação estática de código (zero warnings tolerados)
npm run lint

# Checagem de tipos (tsc) e build de produção (vite)
npm run build
```

### Publicação do frontend pelo GitHub Actions

Para publicar a aplicação, configure as variáveis de repositório `VITE_AUTH_MODE` (valor `firebase`), `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN` e `VITE_API_BASE_URL` (URL HTTPS). O push em `main` usa esses valores para produção.

Para habilitar o preview interativo dos PRs, configure as mesmas cinco variáveis com o prefixo `PREVIEW_`, por exemplo `PREVIEW_VITE_API_BASE_URL`. Use a API de homologação, com Auth e Firestore de um projeto Firebase próprio. Autorize a origem do canal de preview no CORS dessa API e no Firebase Auth de homologação para o login Google.

Se as cinco variáveis de preview estiverem ausentes, o CI testa o build e publica apenas um aviso estático no canal do PR. Uma configuração parcial ou que reutilize a API ou o projeto Firebase de produção interrompe a publicação.

## Calendário do MVP

| Marco | Período em 2026 | Trabalho previsto |
| --- | --- | --- |
| [Sprint 1](https://github.com/AI-Lab-G5/CarbonTrace/milestone/1) | 04/10 a 18/10 | Definir o produto e a arquitetura e preparar a primeira integração entre interface e API. |
| [Sprint 2 · CP2](https://github.com/AI-Lab-G5/CarbonTrace/milestone/2) | 19/10 a 02/11 | As dez issues do CP2 reúnem cadastro de unidades e fontes, coleta mensal e cálculo com fatores versionados (J1–J3). |
| [Sprint 3 · CP3](https://github.com/AI-Lab-G5/CarbonTrace/milestone/3) | 02/11 a 16/11 | As issues #33 a #37 tratam da integração de J1–J4 em produção, do dashboard por região e mês e da validação do plano de custo zero. Demonstração em 15/11. |
| [Sprint 4 · CP4 e Demo Day](https://github.com/AI-Lab-G5/CarbonTrace/milestone/4) | 16/11 a 08/12 | As issues #46 a #50 cobrem o aceite de J1–J5, o contrato v0.4.0, as revisões de consumo, o dashboard e as exportações PDF/CSV. A validação inclui Lighthouse, carga com k6, rollback e auditoria de custos. CP4 em **29/11**. |

**03/12 · Apresentação prévia (remota).** A equipe apresenta aos professores uma versão praticamente finalizada do projeto.

**08/12 · Apresentação oficial.** A equipe apresenta o resultado final após concluir os pequenos detalhes e incorporar os ajustes sugeridos na prévia. O local e a programação serão divulgados posteriormente.

### Recorte histórico do CP2

O alvo aprovado é um CRUD de consumos para um único perfil funcionario, com login individual e acesso às unidades da própria empresa. Fontes: eletricidade, diesel, gasolina e GLP; eletricidade kWh/MWh, diesel/gasolina L e GLP kg. Gás natural e resíduos/Escopo 3 presentes no seed antigo não fazem parte do catálogo aprovado.

O CP2 reuniu dez issues na Sprint 2 para cadastro de unidades e fontes (J1), coleta mensal validada (J2) e cálculo com fatores versionados (J3). J4/J5 (dashboard/ranking/mediana e PDF/CSV) continuam no MVP para as etapas seguintes. Revisões concorrentes, cancelamento avançado, snapshots completos da rede e idempotência de 24h não bloqueiam este gate.

O código desta base ainda contém atalhos e decisões anteriores. Este texto não declara o CP2 entregue: papéis antigos/cabeçalhos debug, floats, seed com fontes excluídas e Rules permissivas precisam de adequação pelas issues existentes. Não usar a documentação ou os testes já existentes como prova automática do recorte novo.

Ver [distribuição e diferenças observadas](docs/planejamento-checkpoint-2.md), [decisão de produto](https://github.com/AI-Lab-G5/documentacao/blob/main/docs/adr/ADR-008-recorte-crud.md) e [backlog completo](https://github.com/AI-Lab-G5/documentacao/blob/main/docs/backlog/MoSCoW.md). A OpenAPI de docs/api/openapi.yaml deste repositório descreve a base anterior; o contrato-alvo 0.2.0 está em documentacao e não comprova compatibilidade do código atual.
