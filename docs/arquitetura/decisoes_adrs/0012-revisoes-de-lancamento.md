# ADR-012 — Revisões de lançamento, correção retroativa e cancelamento lógico

**Status:** Aceito · **Data:** 2026-11-30 · **Autor:** Backend

Decisão tomada para o CA-03 da issue #48 (Checkpoint 4). Junto com o
[ADR-014](0014-idempotencia-por-cabecalho.md), **substitui o
[ADR-006](0006-idempotencia-de-lancamentos.md)**.

## Contexto

Até o CP3, mudar um lançamento era lançá-lo de novo: o `PUT` sobrescrevia o
documento. O valor anterior sumia. Para um inventário auditado isso tem dois
problemas:

1. **Não dá para responder "qual era este número no relatório de março?"**
   depois que alguém o corrigiu.
2. **Duas pessoas corrigindo ao mesmo tempo** — a segunda a gravar apaga a
   correção da primeira, e ninguém fica sabendo.

## Decisão

**1. Lançamento nunca é sobrescrito; cada mudança é uma revisão.**

| Rota | Efeito |
|---|---|
| `POST /v1/consumos` | Cria a revisão 1, status `ativo`. Combinação unidade/competência/fonte já existente → **409** |
| `POST /v1/consumos/{id}/corrigir` | Grava a revisão N+1 com a nova quantidade |
| `POST /v1/consumos/{id}/cancelar` | Grava a revisão N+1 com status `cancelado` |
| `GET /v1/consumos/{id}/revisoes` | Lista o histórico |
| `POST /v1/consumos/{id}/recalculo?revisao=N` | Refaz a conta de qualquer revisão |

O `PUT /v1/consumos` foi removido.

Cada revisão fica em `consumos/{id}/revisoes/{NNNN}` e guarda **o lançamento
inteiro** como estava naquele momento — quantidade, conversão, fator, versão
do fator, emissão —, além de tipo, motivo, autor e data. Não guarda só o que
mudou: assim cada revisão é legível e recalculável sozinha. Revisões são
gravadas com `create()` e nunca reescritas.

O documento do lançamento guarda a revisão vigente (`revisao_atual`) e é o
que as listagens e os snapshots leem.

**2. Controle de concorrência otimista, decidido dentro da transação.**

Toda correção e todo cancelamento mandam `revisao_base`: o `revisao_atual`
que a tela tinha quando a pessoa começou a editar. Numa única transação, o
servidor:

1. lê o lançamento;
2. se `revisao_atual ≠ revisao_base`, devolve **409** — alguém alterou antes;
3. senão, grava a revisão N+1 e atualiza o lançamento.

É "otimista" porque não trava o lançamento enquanto a pessoa edita: parte do
princípio de que conflito é raro e só confere ao gravar. Travar deixaria
registros presos quando o navegador fecha no meio da edição.

O ponto delicado é **onde** a conferência acontece. Se ela usar uma leitura
feita fora da transação, entre essa leitura e a gravação cabe outra correção,
e as duas passam. A leitura que decide é sempre a de dentro da transação. O
teste de concorrência (`tests/test_concorrencia.py`) dispara oito correções
simultâneas e foi conferido por mutação contra esse defeito específico.

**3. Correção muda a quantidade, não a metodologia.**

A correção usa a **mesma versão de fator** da revisão atual, e não a versão
vigente hoje. Se uma versão nova de fatores passar a cobrir o mesmo mês,
corrigir um erro de digitação não troca o fator sem ninguém pedir. Trocar de
metodologia é outra operação, fora do escopo do CP4.

**4. Cancelamento é lógico e definitivo.**

Cancelar grava uma revisão com status `cancelado`, preservando os números —
o histórico mostra exatamente o valor que deixou de contar. Nada é apagado.
Cancelado não volta a ser ativo, não aceita correção, e **a combinação
unidade/competência/fonte continua reservada**: um `POST` novo para ela dá
409. Se cancelar liberasse a chave, "cancelar e lançar de novo" viraria um
jeito de contornar a correção, e o histórico da combinação se partiria em
dois documentos sem ligação.

**5. Motivo obrigatório.**

Correção e cancelamento sem motivo dão 422. Num inventário auditável, um
número que mudou sem justificativa é indistinguível de um adulterado.

## Consequências

**A favor.** Qualquer número já publicado continua reproduzível, mesmo depois
de corrigido ou cancelado. Conflito de edição vira um 409 com mensagem
("recarregue"), e não uma perda silenciosa.

**Contra.** Uma escrita vira duas (lançamento + revisão), o que dobra o custo
de gravação. O volume é pequeno — um lançamento por fonte por loja por mês —
e não pesa no plano gratuito.

**Quebra de contrato.** O front precisa: criar com `POST` (201, e não 200);
alterar com `/corrigir` mandando `revisao_base`; e tratar o 409 de revisão
desatualizada recarregando o lançamento. Ver PR-2 da #48.

## Alternativas descartadas

**Sobrescrever e manter um log à parte.** O log viraria uma segunda fonte da
verdade, que pode divergir da primeira. Com as revisões, o histórico *é* o
dado.

**Trava pessimista (lock).** Trava enquanto edita. Exige liberar a trava
quando o navegador fecha, o que não dá para garantir; registros ficariam
presos até um tempo de expiração.

**Correção pelo fator vigente.** Discutido no item 3: mudaria a metodologia
sem ninguém pedir.
