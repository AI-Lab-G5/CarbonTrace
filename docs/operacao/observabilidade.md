# Observabilidade — Logs Estruturados e Correlação de Requisições

**Issue:** #34 (CA-02 e CA-03) · **Implementação:** [observabilidade.py](../../backend/app/observabilidade.py), [health.py](../../backend/app/routers/health.py) · **Testes:** [test_observabilidade.py](../../backend/tests/test_observabilidade.py), [test_health.py](../../backend/tests/test_health.py)

---

## 1. Formato dos logs JSON

Toda requisição HTTP processada pela API gera exatamente **uma linha JSON** em `stdout` (coletada automaticamente pelo painel de Logs do Render e pelo `docker compose logs` local), com os campos:

| Campo | Tipo | Descrição |
| --- | --- | --- |
| `gravidade` | `"INFO" \| "WARNING" \| "ERROR"` | `INFO` para status `< 400`, `WARNING` para `400..499`, `ERROR` para `>= 500`. |
| `requestId` | `string` (UUID v4) | Identificador único da requisição. Também devolvido no cabeçalho HTTP `X-Request-ID` da resposta. |
| `rota` | `string` | Template da rota FastAPI (ex.: `/v1/snapshots/{snapshot_id}/unidades`), **nunca** a URL bruta com parâmetros ou query string. Rotas inexistentes registram `<sem_rota>`. |
| `status` | `integer` | Código HTTP devolvido (`200`, `201`, `401`, `403`, `404`, `500`, `503` etc.). |
| `latenciaMs` | `number` | Tempo total de processamento no servidor em milissegundos (2 casas decimais). |
| `tenantId` | `string \| null` | Identificador da empresa extraído da claim autenticada (`request.state.tenant_id`). |

---

## 2. Regra de `tenantId` nulo/ausente

O campo `tenantId` é sempre emitido na estrutura JSON com valor **`null`** quando não existe contexto autenticado de empresa, especificamente em:

1. **Sondas públicas de saúde e prontidão:** `GET /healthz` e `GET /readyz` (não exigem token).
2. **Erros antes ou durante a autenticação/autorização:** token ausente, malformado, expirado ou inválido (`401`), usuário sem empresa vinculada ou papel diferente de `funcionario` (`403`).
3. **Rotas inexistentes (`404` / `<sem_rota>`)** e falhas inesperadas ocorridas antes da resolução da dependência `funcionario_atual`.

Quando a requisição passa por `funcionario_atual` (`backend/app/auth.py`), `request.state.tenant_id` é preenchido a partir da claim verificada do Firebase ID token e gravado no log.

---

## 3. Política de privacidade e sanitização

O middleware `registrar_requisicao` **nunca** registra:

- cabeçalho `Authorization`, ID tokens, cookies ou chaves/credenciais;
- e-mail, nome de usuário, UID ou qualquer dado pessoal (PII);
- query strings (`?cursor=...`, `?competencia=...`) ou valores reais de path params (usa `route.path`, ex.: `/v1/unidades/{unidade_id}`);
- corpo de requisição (`request body`) ou payload de resposta;
- stack traces ou mensagens internas de exceção no JSON de requisição.

---

## 4. Exemplos sanitizados

### Sucesso autenticado (`200 OK`)

```json
{"gravidade": "INFO", "requestId": "4f8c1d2e-9b3a-4c71-8e20-6a1f9c0b3d12", "rota": "/v1/agregados", "status": 200, "latenciaMs": 142.37, "tenantId": "empresa-demo-a"}
```

### Health check público (`200 OK`, `tenantId: null`)

```json
{"gravidade": "INFO", "requestId": "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d", "rota": "/healthz", "status": 200, "latenciaMs": 0.42, "tenantId": null}
```

### Falha antes da autenticação (`401 Unauthorized`, `tenantId: null`)

```json
{"gravidade": "WARNING", "requestId": "9c8b7a6d-5e4f-4321-8765-abcdef012345", "rota": "/v1/unidades", "status": 401, "latenciaMs": 1.85, "tenantId": null}
```

### Falha interna ou indisponibilidade (`500` / `503`)

```json
{"gravidade": "ERROR", "requestId": "7d6e5f4a-3b2c-41d0-9e8f-123456789abc", "rota": "/readyz", "status": 503, "latenciaMs": 318.91, "tenantId": null}
```

---

## 5. Como localizar uma requisição pelo `requestId`

1. **Obter o identificador no cliente:**
   - No navegador (DevTools → aba **Network** → clique na requisição → **Response Headers**), copie o valor de `X-Request-ID` (exposto via CORS `expose_headers: ["X-Request-ID"]`).
   - Em chamadas via `curl`:
     ```bash
     curl -i https://carbontrace-api-tyn2.onrender.com/healthz | grep -i x-request-id
     ```
2. **Filtrar nos logs do Render (produção):**
   - Acesse o painel do Render → serviço `carbontrace-api` → aba **Logs**.
   - Cole o UUID do `X-Request-ID` na barra de busca de logs.
   - A linha JSON correspondente exibirá `gravidade`, `rota`, `status`, `latenciaMs` e `tenantId`.
3. **Filtrar localmente (Docker Compose):**
   ```bash
   docker compose logs backend | grep "<requestId>"
   ```

---

## 6. Sondas públicas (CA-02)

- `GET /healthz`: prova de vida do processo; não acessa Firestore nem serviços externos; retorna `200` com `status`, `servico`, `emulador` e `commit` (`RENDER_GIT_COMMIT`).
- `GET /readyz`: verifica conectividade real com o Firestore (`collection("fatores").limit(1).get()`). Retorna `200` (`{"status": "pronto", "dependencia": "firestore"}`) ou `503` (`{"status": "indisponivel", "dependencia": "firestore"}`) sem expor detalhes internos. A falha do Firestore não derruba `/healthz`.
