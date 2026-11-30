# Contrato Integrado de J4 — Agregados, Snapshots e Dashboard

**Issue:** #34 (CA-01) · **Dependências:** #35 (Backend), #36 (Frontend) · **Contrato OpenAPI:** [openapi.yaml](openapi.yaml) · **ADR:** [ADR-010](../arquitetura/decisoes_adrs/0010-snapshots-de-agregados.md)

Este documento consolida o contrato HTTP e as regras de negócio da Jornada 4 (Dashboard e Agregados) acordados entre Tech Lead, Backend e Frontend para o Checkpoint 3.

---

## 1. Princípios do contrato

1. **Leitura nunca gera escrita:** nenhuma rota `GET` cria, altera ou recalcula snapshots. A produção de agregados ocorre exclusivamente via `POST /v1/snapshots`.
2. **Precisão decimal ponta a ponta:** todos os valores monetários/emissões (`total_kg_co2e`, `emissao_kg_co2e`, `mediana_kg_co2e`, `desvio_percentual`) trafegam como **string decimal** (calculados com `Decimal` e `ROUND_HALF_EVEN` com 3 casas no servidor). O frontend nunca soma nem calcula mediana no cliente.
3. **Isolamento por tenant:** todas as rotas de J4 exigem `Authorization: Bearer <id_token>` com `tenant_id` e `papel: "funcionario"` vindos das custom claims do token. Snapshot de outro tenant retorna `404` (não `403`, para não revelar existência).
4. **Total e mediana cobrem todo o snapshot autorizado:** `total_kg_co2e`, `por_regiao`, `por_escopo` e `mediana_kg_co2e` representam o conjunto completo de dados do snapshot do tenant, **independentemente da página** retornada em `/unidades`.

---

## 2. Rotas de J4

| Método e Rota | Finalidade | Status principais |
| --- | --- | --- |
| `POST /v1/snapshots` | Gera (ou reutiliza) o snapshot imutável de uma competência (`{"competencia": "AAAA-MM"}`). | `201` (nova versão, `criado: true`), `200` (conteúdo idêntico, `criado: false`), `422` |
| `GET /v1/agregados?competencia=AAAA-MM` | Atalho do dashboard: retorna o snapshot vigente (maior versão) da competência, com totais prontos (`total_kg_co2e`, `por_regiao`, `por_escopo`). | `200`, `404` (sem snapshot gerado para a competência) |
| `GET /v1/snapshots` | Lista snapshots do tenant com paginação por cursor. | `200` |
| `GET /v1/snapshots/{snapshot_id}` | Retorna um snapshot específico (imutável), com totais prontos por região e escopo. | `200`, `404` |
| `GET /v1/snapshots/{snapshot_id}/unidades` | Lista as linhas por unidade do snapshot, ordenadas por posição no ranking e paginadas por cursor. | `200`, `404` |
| `GET /v1/snapshots/{snapshot_id}/comparacao` | Retorna ranking, mediana, desvio percentual e alertas de anomalia (`|desvio| > 50%`) sobre todas as unidades elegíveis do snapshot. | `200`, `404` |

> **Rota obsoleta:** `GET /v1/consolidado` permanece marcada como `deprecated: true` apenas para compatibilidade temporária e **não** deve ser usada pelo dashboard de J4.

---

## 3. Filtros e paginação por cursor

### Filtros suportados no CP3

| Dimensão | Onde é aplicada | Formato / Regra |
| --- | --- | --- |
| **Competência** | `POST /v1/snapshots` (body), `GET /v1/agregados?competencia=`, `GET /v1/snapshots?competencia=` | `AAAA-MM` (ex.: `2026-10`). Ao trocar competência no frontend, limpar `snapshot_id` selecionado. |
| **Snapshot** | Path `{snapshot_id}` em `/v1/snapshots/{id}`, `/unidades` e `/comparacao` | `{AAAA-MM}_v{NNN}` (ex.: `2026-10_v001`). Permite consultar tanto a versão vigente quanto versões históricas preservadas. |
| **Região** | `GET /v1/snapshots/{id}/unidades?regiao=SP` + totais pré-agregados em `snapshot.por_regiao` | Sigla da UF em 2 letras maiúsculas (normalizada no servidor via `.strip().upper()`), ou `"--"` para unidades sem região. |
| **Escopo** | Totais pré-agregados em `snapshot.por_escopo` (`"1"` ou `"2"`) | Escopo 1 (emissões diretas: diesel, gasolina, GLP) e Escopo 2 (eletricidade). O frontend filtra/destaca o recorte a partir de `por_escopo` sem recalcular consumos brutos. |
| **Unidade** | Linhas em `GET /v1/snapshots/{id}/unidades` e detalhe individual em `GET /v1/unidades/{unidade_id}` | Cada linha traz `unidade_id`, `unidade_nome`, `regiao`, `emissao_kg_co2e`, `fontes_lancadas`, `unidade_ativa`, `posicao`. |

### Paginação por cursor (padrão 20 / máximo 100)

Aplica-se a `GET /v1/snapshots` e `GET /v1/snapshots/{snapshot_id}/unidades`:

- `limite`: inteiro entre `1` e `100` (padrão `20`). Valores fora da faixa retornam `422`.
- `cursor`: opaco, corresponde ao campo `proximo_cursor` da página anterior (`null` quando não há próxima página).
- Envelope de resposta (`Pagina[T]`):
  ```json
  {
    "itens": [],
    "total_na_pagina": 20,
    "limite": 20,
    "proximo_cursor": "unidade-020"
  }
  ```

---

## 4. Região e tratamento explícito de unidade sem região

1. **Origem da região:** no modelo atual, a região de cada lançamento é obtida do campo `uf` do cadastro da unidade (`tenants/{tenantId}/unidades/{unidadeId}`), normalizado com `.strip().upper()` (2 letras maiúsculas, ex.: `SP`, `RJ`, `MG`).
2. **Preservação no snapshot:** no momento de `POST /v1/snapshots`, a região resolvida é gravada de forma **imutável** tanto no agregado `por_regiao` do documento do snapshot quanto em cada documento da subcoleção `snapshots/{snapshot_id}/unidades/{unidade_id}`. Alterações futuras no cadastro da unidade não alteram snapshots já publicados.
3. **Unidade sem região (tratamento explícito):** se uma unidade tiver `uf` ausente, `null` ou vazia/espaços no momento da geração, ela **não é excluída** do total da rede nem das linhas do snapshot. Ela recebe o marcador explícito **`"--"`**:
   - aparece em `por_regiao` com `"regiao": "--"`;
   - aparece em `/unidades` com `"regiao": "--"` e pode ser filtrada via `?regiao=--`;
   - deve ser exibida pelo frontend como pendência cadastral ("Sem região / UF pendente").

---

## 5. Ranking, mediana, alertas e pendências

### Ranking e mediana (`GET /v1/snapshots/{snapshot_id}/comparacao`)

- **Abrangência:** calculado sobre **todas as unidades elegíveis do snapshot** (nunca apenas sobre a página atual de `/unidades`).
- **Critério de elegibilidade no CP3:** unidade com `unidade_ativa == true` e `fontes_lancadas > 0`.
- **Regras de disponibilidade (`disponivel`):**
  - Requer no mínimo **3 unidades elegíveis** e **mediana > 0**.
  - Quando não atendido, retorna `200` com `disponivel: false` e `motivo` descritivo (não é erro HTTP).
- **Regra de alerta:** `alerta: true` somente quando `|desvio_percentual| > 50%`. Desvio exatamente igual a `+50%` ou `-50%` resulta em `alerta: false`.

### Pendências e limitações explícitas do CP3

- **Pendências visíveis no contrato atual:**
  - Competência sem snapshot gerado (`404` em `GET /v1/agregados` com orientação para gerar via `POST /v1/snapshots`);
  - Unidades sem UF cadastrada marcadas explicitamente com `"regiao": "--"`;
  - Unidades com `fontes_lancadas == 0` (excluídas da elegibilidade de comparação).
- **Pendência registrada (não declarada pronta no CP3):** o conceito de *fontes esperadas por unidade* (para distinguir coleta parcial de coleta completa por loja) depende de evolução do cadastro de unidades (lacuna L-03 em [rastreabilidade.md](../rastreabilidade.md) e [ADR-010](../arquitetura/decisoes_adrs/0010-snapshots-de-agregados.md)). A aritmética de mediana, ranking e limiar de ±50% já está implementada e testada no servidor.

---

## 6. Evidências e rastreabilidade

- Implementação: [backend/app/routers/snapshots.py](../../backend/app/routers/snapshots.py), [backend/app/services/snapshots.py](../../backend/app/services/snapshots.py), [backend/app/dominio/agregacao.py](../../backend/app/dominio/agregacao.py).
- Testes automatizados: [backend/tests/test_api_snapshots.py](../../backend/tests/test_api_snapshots.py), [backend/tests/test_dominio_agregacao.py](../../backend/tests/test_dominio_agregacao.py).
- Contrato OpenAPI sincronizado e validado pelo CI (`lint`): [docs/api/openapi.yaml](openapi.yaml).

## Extensões de completude e filtro por unidade

`GET /v1/snapshots/{id}/unidades` aceita `unidade_id` exato em conjunto
com `regiao`. O filtro é aplicado antes da paginação. Os totais e a
mediana continuam representando o snapshot inteiro.

Snapshots novos preservam `fontes_esperadas` do cadastro no momento da
geração e `fontes_faltantes` por unidade ativa. Uma coleta registrada
com valor zero conta como coleta. Unidades ativas com fontes esperadas
e sem lançamento também aparecem, sem posição no ranking, e não
alteram os totais. `unidades_pendentes` resume as unidades com faltas
e `regioes_disponiveis` inclui UFs com pendências mesmo sem totais.
Os campos novos ficam nulos em snapshots antigos que não os registraram.
Alterar a configuração pode gerar outra versão para a mesma competência.

`PUT /v1/consumos?somente_criar=true` retorna 409 se já tiver um
lançamento na mesma unidade, fonte e competência. A criação usa a
precondição de inexistência do documento no Firestore. O modo padrão
do endpoint continua compatível com as integrações existentes.
