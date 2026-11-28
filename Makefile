# Makefile - raiz do repo CarbonTrace (compatível com Windows, Linux e macOS).
COMPOSE = docker compose -f docker-compose.yml --project-directory .

ifeq ($(OS),Windows_NT)
  PYTHON := $(if $(wildcard backend/.venv/Scripts/python.exe),backend\.venv\Scripts\python.exe,python)
  PYTEST := $(if $(wildcard backend/.venv/Scripts/pytest.exe),.venv\Scripts\pytest.exe,pytest)
  RUFF   := $(if $(wildcard backend/.venv/Scripts/ruff.exe),.venv\Scripts\ruff.exe,ruff)
  DEVNULL := nul
  define ENSURE_ENV
	@if not exist "$(subst /,\,$(1))" (copy /Y "$(subst /,\,$(2))" "$(subst /,\,$(1))" >nul && echo [setup] $(1) criado) else (echo [setup] $(1) ja existe)
  endef
  define CHECK_DOCKER
	@docker info >nul 2>&1 || (echo [erro] Docker nao esta rodando. Inicie o Docker Desktop e tente novamente. && exit /b 1)
  endef
else
  PYTHON := $(if $(wildcard backend/.venv/bin/python),backend/.venv/bin/python,python3)
  PYTEST := $(if $(wildcard backend/.venv/bin/pytest),.venv/bin/pytest,pytest)
  RUFF   := $(if $(wildcard backend/.venv/bin/ruff),.venv/bin/ruff,ruff)
  DEVNULL := /dev/null
  define ENSURE_ENV
	@if [ ! -f "$(1)" ]; then cp "$(2)" "$(1)" && echo "[setup] $(1) criado"; else echo "[setup] $(1) ja existe"; fi
  endef
  define CHECK_DOCKER
	@docker info >/dev/null 2>&1 || (echo "[erro] Docker nao esta rodando. Inicie o Docker e tente novamente." && exit 1)
  endef
endif

.DEFAULT_GOAL := help

help:
	@echo CarbonTrace - Comandos disponiveis:
	@echo   make setup         - Cria os arquivos .env e faz o build das imagens Docker
	@echo   make dev           - Garante os .env e sobe a stack completa em desenvolvimento
	@echo   make dev-d         - Sobe a stack completa em segundo plano - detached
	@echo   make dev-front     - Sobe emulador + backend no Docker e frontend Vite com HMR
	@echo   make up            - Alias para docker compose up --build
	@echo   make stop          - Para os containers sem remover
	@echo   make down          - Para e remove os containers
	@echo   make logs          - Acompanha os logs dos containers
	@echo   make ps            - Lista containers ativos
	@echo   make psa           - Lista todos os containers
	@echo   make seed          - Roda os scripts de seed no emulador
	@echo   make test          - Executa os testes unitarios do backend
	@echo   make test-frontend - Executa os testes do frontend
	@echo   make lint-backend  - Executa ruff check no backend
	@echo   make lint-frontend - Executa eslint no frontend
	@echo   make docs-lint     - Normaliza e valida o contrato OpenAPI

env:
	$(call ENSURE_ENV,backend/.env,backend/.env.example)
	$(call ENSURE_ENV,frontend/.env,frontend/.env.example)

check-docker:
	$(CHECK_DOCKER)

setup: env check-docker
	@echo [setup] Construindo imagens Docker do CarbonTrace...
	$(COMPOSE) build
	@echo [setup] Ambiente pronto. Rode "make dev" para iniciar.

dev: env check-docker
	@echo [dev] Iniciando CarbonTrace...
	@echo [dev] Frontend:          http://localhost:3000
	@echo [dev] Backend API:       http://localhost:8000
	@echo [dev] API Docs Swagger:  http://localhost:8000/docs
	@echo [dev] Firebase Emulator: http://localhost:4000
	@echo [dev] Contas demo: demo-a@carbontrace.local / demo-b@carbontrace.local - senha: carbontrace-demo
	$(COMPOSE) up --build

dev-d: env check-docker
	$(COMPOSE) up --build -d
	@echo [dev] CarbonTrace rodando em segundo plano:
	@echo [dev] Frontend:          http://localhost:3000
	@echo [dev] Backend API:       http://localhost:8000/docs
	@echo [dev] Firebase Emulator: http://localhost:4000

dev-front: env check-docker
	-$(COMPOSE) stop frontend >$(DEVNULL) 2>&1
	$(COMPOSE) up -d --build backend
	@echo [dev-front] Backend e emulador no Docker. Iniciando Vite HMR em http://localhost:3000...
	cd frontend && npm run dev

up: check-docker
	$(COMPOSE) up --build

stop:
	$(COMPOSE) stop

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps

psa:
	$(COMPOSE) ps -a

seed: check-docker
	$(COMPOSE) run --rm seed

# Backend: lint e testes unitários (os de emulador pulam sem FIRESTORE_EMULATOR_HOST)
test:
	cd backend && $(PYTEST)

test-frontend:
	cd frontend && npm test

lint-backend:
	cd backend && $(RUFF) check .

lint-frontend:
	cd frontend && npm run lint

# Contrato OpenAPI: normaliza e valida (mesma sequência do CI)
docs-lint:
	$(PYTHON) scripts/patch_openapi.py
	npx --yes @redocly/cli lint docs/api/openapi.yaml

.PHONY: help env check-docker setup dev dev-d dev-front up stop down logs ps psa seed test test-frontend lint-backend lint-frontend docs-lint
