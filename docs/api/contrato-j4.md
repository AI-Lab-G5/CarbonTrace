# Contrato Integrado MVP v0.4.0 — J1 a J5 (Snapshots, Revisões e Exportação)

**Issues:** #47 (CA-01, CA-03), #34, #48 (Backend), #49 (Frontend) · **Contrato OpenAPI:** [openapi.yaml](openapi.yaml) (`version: 0.4.0`)  
**ADRs relacionados:** [ADR-007](../arquitetura/decisoes_adrs/0007-modelo-de-dados-multi-tenant.md), [ADR-009](../arquitetura/decisoes_adrs/0009-aritmetica-decimal-e-arredondamento.md), [ADR-010](../arquitetura/decisoes_adrs/0010-snapshots-de-agregados.md), [ADR-012](../arquitetura/decisoes_adrs/0012-revisoes-de-lancamento.md), [ADR-013](../arquitetura/decisoes_adrs/0013-exportacao-de-snapshots.md), [ADR-014](../arquitetura/decisoes_adrs/0014-idempotencia-por-cabecalho.md)

Este documento consolida o contrato HTTP **congelado na versão `0.4.0`** entre Tech Lead, Backend (`@felipeduque7`) e Frontend (`@heitormontt`) para o fechamento do MVP no Checkpoint 4.

---

## 1. Princípios do contrato v0.4.0

1. **Paginação global `20/100`:** toda rota paginada (`GET /v1/unidades`, `GET /v1/consumos`, `GET /v1/snapshots`, `GET /v1/snapshots/{id}/unidades`) usa cursor opaco com `limite` padrão `20` e máximo `100` (`1 <= limite <= 100`).
2. **Precisão decimal homologada (ADR-009):** `Decimal` com `ROUND_HALF_EVEN` em 3 casas por lançamento + soma exata das parcelas já arredondadas. Valores trafegam como string decimal; o frontend não calcula totais nem mediana no cliente.
3. **Leitura nunca gera escrita:** nenhuma rota `GET` cria ou altera snapshots. Toda agregação nasce em `POST /v1/snapshots`.
4. **Isolamento multi-tenant 100%:** `tenant_id` e `papel: "funcionario"` vêm das custom claims do Firebase ID token; recurso de outro tenant retorna `404`.
5. **Total e mediana cobrem todo o snapshot autorizado:** independem da página retornada em `/unidades`.

---

## 2. Resumo das operações congeladas (v0.4.0)

### J1 — Cadastro e gestão de unidades

| Método e Rota | Regras principais |
| --- | --- |
| `POST /v1/unidades` | Exige `codigo` único por empresa (`409` em duplicata), `nome`, `cidade`, `uf` (2 letras), `ativa` (padrão `true`) e `fontes_esperadas` (lista de `fonte_id` do catálogo). |
| `GET /v1/unidades` | Paginado por cursor (`20/100`). |
| `GET /v1/unidades/{unidade_id}` | Retorna detalhe da unidade do tenant (`404` se inexistente ou de outro tenant). |
| `PATCH /v1/unidades/{unidade_id}` | Edita campos cadastrais, `fontes_esperadas` e desativa/reativa (`ativa: false/true`), preservando histórico de lançamentos e snapshots. |

### J2 / J3 — Lançamentos, revisões imutáveis, recálculo e idempotência 24h

> **`PUT /v1/consumos` foi removido no CP4** (ver [ADR-012](../arquitetura/decisoes_adrs/0012-revisoes-de-lancamento.md) e [ADR-006](../arquitetura/decisoes_adrs/0006-idempotencia-de-lancamentos.md)).

| Método e Rota | Regras principais |
| --- | --- |
| `POST /v1/consumos` | Cria a revisão `1` para `(unidade_id, competencia, fonte_id)`. Devolve `409` se já houver lançamento ativo ou chave cancelada. Aceita cabeçalho opcional `Idempotency-Key` (janela de 24h; mesma chave + mesmo corpo devolve a resposta original; mesma chave + corpo diferente devolve `409` — [ADR-014](../arquitetura/decisoes_adrs/0014-idempotencia-por-cabecalho.md)). |
| `POST /v1/consumos/{consumo_id}/corrigir` | Exige `quantidade`, `unidade_medida`, `motivo` e `revisao_base` (controle otimista de concorrência: `409` se `revisao_base` divergir da revisão atual). Cria nova revisão imutável; aceita `Idempotency-Key`. |
| `POST /v1/consumos/{consumo_id}/cancelar` | Cancelamento lógico exigindo `motivo` e `revisao_base` (`409` em conflito de concorrência). Lançamento cancelado sai de novos snapshots sem apagar histórico. |
| `GET /v1/consumos/{consumo_id}/revisoes` | Lista o histórico imutável de revisões do lançamento com autoria, data e motivo. |
| `POST /v1/consumos/{consumo_id}/recalculo?revisao=N` | Reproduz o cálculo da revisão vigente (ou da revisão histórica `N` informada) usando o fator da versão original, provando reprodutibilidade exata. |

### J4 — Snapshots, macrorregião IBGE, pendências e comparação

| Método e Rota | Regras principais |
| --- | --- |
| `POST /v1/snapshots` | Gera (ou reutiliza por impressão digital) snapshot imutável da competência (`201` criado / `200` reutilizado), gravando totais, linhas por unidade (ordenadas pelo ranking), itens detalhados, empresa e aviso de fator preliminar. |
| `GET /v1/agregados?competencia=AAAA-MM` | Atalho para o snapshot vigente da competência (`404` se ainda não gerado). |
| `GET /v1/snapshots` | Lista snapshots do tenant, filtrável por `competencia`, paginado (`20/100`). |
| `GET /v1/snapshots/{snapshot_id}` | Retorna o snapshot com `total_kg_co2e`, `por_regiao`, `por_escopo`, `unidades_pendentes`, `regioes_disponiveis`, `empresa_nome`, `versoes_de_fator` e `tem_fator_preliminar`. |
| `GET /v1/snapshots/{snapshot_id}/unidades` | Paginado (`20/100`) na ordem do ranking, com filtros `?regiao=` (aceita macrorregião IBGE ou sigla da UF traduzida no servidor) e `?unidade_id=`. Cada linha expõe `situacao` (`coleta_completa`, `parcial`, `sem_coleta` etc.), `pendencias` / fontes faltantes, `emissao_kg_co2e` e `posicao`. |
| `GET /v1/snapshots/{snapshot_id}/comparacao` | Ranking e desvio percentual contra a mediana sobre todas as unidades elegíveis (**ativas com `coleta_completa`**). Alerta apenas para `|desvio| > 50%` com >= 3 elegíveis e mediana positiva. |

### J5 — Exportação auditável a partir do snapshot imutável

| Método e Rota | Regras principais |
| --- | --- |
| `GET /v1/snapshots/{snapshot_id}/exportar.csv` | `text/csv; charset=utf-8` com coluna `secao` (`snapshot`, `regiao`, `escopo`, `unidade`, `item`), separador vírgula e ponto decimal. Lido exclusivamente do snapshot gravado. |
| `GET /v1/snapshots/{snapshot_id}/exportar.pdf` | `application/pdf` com totais, unidades/pendências, comparação com a mediana, lançamentos com autoria, metodologia, aviso de fator preliminar (quando aplicável) e aviso explícito de que o relatório não constitui certificação. Mesmos números do dashboard e do CSV. |

---

## 3. Região (Macrorregião IBGE) e unidade sem região

1. **Derivação determinística:** a região do snapshot no CP4 é a **Macrorregião do IBGE** derivada da `UF` cadastrada na unidade (`Norte`, `Nordeste`, `Centro-Oeste`, `Sudeste`, `Sul` — ex.: `DF` → `Centro-Oeste`), preservada imutavelmente no snapshot.
2. **Filtro amigável:** `GET /v1/snapshots/{id}/unidades?regiao=` aceita o nome da macrorregião em qualquer caixa ou a sigla da UF (traduzida automaticamente pelo servidor).
3. **UF ausente ou desconhecida:** não é descartada do total nem das linhas; cai explicitamente em `"--"`, visível como pendência cadastral.

---

## 4. Evidências e rastreabilidade

- Contrato OpenAPI v0.4.0 sincronizado e validado pelo Redocly CLI: [docs/api/openapi.yaml](openapi.yaml).
- Cobertura 100% de autorização e isolamento multi-tenant: [test_autorizacao.py](../../backend/tests/test_autorizacao.py) e [test_isolamento_tenant.py](../../backend/tests/test_isolamento_tenant.py).
