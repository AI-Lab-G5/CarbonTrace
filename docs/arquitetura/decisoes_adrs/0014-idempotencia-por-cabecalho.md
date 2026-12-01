# ADR-014 — Idempotência por `Idempotency-Key`, janela de 24 horas

**Status:** Aceito · **Data:** 2026-11-30 · **Autor:** Backend

> Numerado originalmente como ADR-011, que colidia com o
> [ADR-011 do Plano Custo Zero](0011-plano-custo-zero-e-render.md) (#34),
> registrado antes. Renumerado em 01/12/2026; o conteúdo não mudou.

Decisão tomada para o CA-02 da issue #48 (Checkpoint 4). Junto com o
[ADR-012](0012-revisoes-de-lancamento.md), **substitui o
[ADR-006](0006-idempotencia-de-lancamentos.md)**: o `PUT /v1/consumos` foi
trocado por `POST` com 409 em duplicado (CA-03).

## Contexto

O ADR-006 protegia contra envio duplicado pela **chave natural**: o id do
lançamento vinha do conteúdo (`unidade_competencia_fonte`), e reenviar
sobrescrevia em vez de duplicar. Funcionava, mas misturava duas situações que
o contrato v0.4.0 agora separa:

| Situação | O que é | O que o contrato pede |
|---|---|---|
| O mesmo pedido chegou duas vezes | Reenvio de rede, duplo clique | Devolver a resposta anterior |
| Dois pedidos diferentes para o mesmo recurso | Conflito de verdade | **409** (CA-03) |

Com sobrescrita, as duas viram a mesma coisa. Com 409 puro, o reenvio de rede
vira um erro mostrado a quem não errou: o servidor gravou, o celular perdeu o
sinal antes da resposta, o aplicativo tenta de novo — e recebe "já existe".

## Decisão

O cliente envia `Idempotency-Key: <valor qualquer>` nas escritas. O servidor
guarda, por 24 horas, a resposta associada a essa chave.

| Chave | Corpo | Resultado |
|---|---|---|
| Nova | — | Executa e guarda a resposta |
| Já usada, dentro de 24h | Igual | Devolve a resposta guardada, **sem gravar** |
| Já usada, dentro de 24h | Diferente | **409** |
| Já usada, há mais de 24h | Qualquer | Tratada como nova |
| Ausente | — | Executa normalmente, sem proteção |

**O escopo nunca é a chave sozinha:** é `tenant_id` + `uid` + `operação` +
`recurso`. A chave é escolhida pelo cliente, então pode colidir — entre
empresas, entre usuários, entre operações. Procurada dentro do escopo
completo, uma chave reaproveitada em outro contexto simplesmente não é
encontrada.

**Corpo comparado normalizado** (`sort_keys`): dois JSON com os mesmos campos
em ordem diferente são o mesmo pedido.

**Mesma chave com corpo diferente é 409, não "devolve a anterior".** É quase
sempre defeito de cliente reaproveitando a chave, e devolver a resposta
antiga faria o chamador acreditar que gravou algo que não gravou.

Registros em `/tenants/{empresa}/idempotencia/{hash do escopo}`. O id é um
SHA-256 do escopo, porque `uid` e chave vêm de terceiros e podem conter barra,
que quebraria o caminho do documento.

## Consequências

**A favor.** Reenvio de rede deixa de ser problema sem que o 409 do CA-03
perca o sentido. A garantia vale para qualquer escrita que adote o cabeçalho
— `POST /v1/unidades`, `POST /v1/consumos`, `/corrigir` e `/cancelar`.

**Contra.** A proteção depende do cliente mandar o cabeçalho; sem ele, o
pedido corre sem proteção. Isso é deliberado — tornar o cabeçalho
obrigatório quebraria todo cliente atual de uma vez — mas significa que o
front (#36) precisa gerar uma chave por **intenção do usuário** (um clique em
"salvar"), não por requisição HTTP. Gerar uma chave nova a cada tentativa
anula o mecanismo.

**Limpeza.** Registros vencidos ficam no banco; a busca os ignora pela data.
Removê-los é trabalho para uma política de TTL do Firestore, configurada na
infraestrutura (#37), não neste código.

## Alternativas descartadas

**Manter a chave natural (ADR-006).** Incompatível com o 409 do CA-03.

**Idempotência só pelo conteúdo, sem cabeçalho.** "Mesmo corpo nas últimas 24h
= reenvio." Falha no caso legítimo de lançar o mesmo valor duas vezes de
propósito — por exemplo, para corrigir e depois desfazer a correção.

**Janela menor que 24h.** O caso que motiva o mecanismo — aplicativo que
perdeu a resposta e tenta de novo depois — pode acontecer horas depois, quando
o celular volta a ter sinal. 24h é o que o contrato fixa.
