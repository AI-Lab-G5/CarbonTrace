# ADR-007 - Modelo de dados e isolamento entre empresas

**Registro original:** Aceito · **Data:** 2026-10-17 · **Autor:** Backend
**Atualização CP4 (#47):** 2026-12-01 · **Status vigente:** Aceito e implementado (coleções CP4 + `deny-all` provado em CI)

## Contexto

O CarbonTrace atende várias redes ao mesmo tempo. Dado da empresa A jamais pode
aparecer para a empresa B - não é preferência, é a condição para alguém
confiar dados de ESG a uma plataforma de terceiros.

No Firestore, vazamento entre clientes costuma vir de um lugar previsível:
coleção plana com campo `tenant_id`, e uma consulta em que o `where` foi
esquecido. A consulta funciona, não dá erro, e retorna tudo.

## Decisão

**O tenant vai no caminho, não num campo.**

```
/tenants/{tenantId}/unidades/{unidadeId}
/tenants/{tenantId}/consumos/{consumoId}
/tenants/{tenantId}/consumos/{consumoId}/revisoes/{revisao}
/tenants/{tenantId}/snapshots/{snapshotId}
/tenants/{tenantId}/snapshots/{snapshotId}/unidades/{posicao}
/tenants/{tenantId}/snapshots/{snapshotId}/itens/{consumoId}
/tenants/{tenantId}/idempotencia/{chave}
/fatores/{versao}                            ← global, somente leitura
/empresas/{codigo}                           ← global, cadastro de código único
/convites/{token}                            ← global, onboarding por convite
```

Esquecer um `where` filtra demais e devolve vazio. Para vazar dado de outra
empresa seria preciso montar explicitamente o caminho dela - erro difícil de
cometer por distração.

**O `tenantId` vem da identidade, nunca do cliente.** Ele é lido de uma custom
claim do token do Firebase Auth, assinada pelo servidor. Nenhuma rota aceita
`tenant_id` como parâmetro. A função `colecao_do_tenant()` é o único caminho
para dados de cliente em todo o backend.

**Recurso de outra empresa devolve 404, não 403.** Distinguir "não existe" de
"existe mas não é seu" vazaria quais ids existem por aí.

## Consequências

**A favor.** O isolamento fica estrutural, não depende de disciplina em cada
consulta. As regras do Firestore ficam curtas, porque casam com o caminho. E
remover um cliente é apagar uma subárvore.

**Contra.** Consulta entre tenants fica inviável - qualquer métrica agregada
do produto exige varrer tenant por tenant. Aceitável: não há essa necessidade
no MVP, e quando houver, o caminho é exportar para BigQuery, não afrouxar o
modelo.

Índices compostos passam a ser por coleção. Para `registros`, filtrado por
competência e unidade, vai ser preciso declará-los em
`firestore.indexes.json` quando o volume crescer.

## Papéis (RBAC) e Security Rules (estado vigente no CP4)

- **Papel único no MVP:** `funcionario`, atribuído via custom claim assinada no Firebase Auth (`tenant_id` e `papel: "funcionario"`), verificado pela dependência `funcionario_atual` em `backend/app/auth.py`.
- **Cobertura de 100% das rotas:** validada automaticamente por `backend/tests/test_autorizacao.py` (incluindo `test_toda_rota_da_aplicacao_esta_declarada`) e `backend/tests/test_isolamento_tenant.py` (outra empresa → `404` em unidades, consumos, revisões, snapshots e exportações CSV/PDF).
- **Firestore Rules `deny-all`:** `firebase/firestore.rules` bloqueia qualquer leitura/escrita direta de cliente (`allow read, write: if false;`). Toda operação passa pela API via Admin SDK. Comprovado automaticamente no CI pelo job `deny-all` (`qa/test_deny_all.py`).

> **Nota histórica:** a tabela legada de 3 papéis (`leitor`, `operador`, `gestor`) e a verificação de papel em Rules do protótipo inicial foram descartadas e não orientam o MVP.

## Alternativas descartadas

**Coleção plana com `where("tenant_id", "==", ...)`.** Mais simples de escrever
e falha de forma perigosa: esquecer o filtro devolve tudo em vez de nada.

**Um projeto Firebase por cliente.** Isolamento perfeito e operação inviável -
cada novo cliente exigiria provisionar projeto, deploy e cota próprios.

**Firestore multi-tenancy nativo.** Existe para Firebase Auth, não para o
Firestore. Não se aplica.
