"""Idempotencia por `Idempotency-Key`, janela de 24h -- CA-02 da #48.

O problema
----------
Conexao ruim, a pessoa toca em "enviar", a tela demora, ela toca de
novo. Ou o celular perde o sinal depois que o servidor ja gravou, o
aplicativo nao recebe a resposta e tenta outra vez. Sem protecao, o
segundo envio vira um segundo registro -- e em silencio, que e o pior
tipo de erro num inventario.

Por que um cabecalho, e nao a chave natural
-------------------------------------------
Ate o CP3 a protecao vinha da chave natural: o id do lancamento era
derivado do conteudo, entao reenviar sobrescrevia em vez de duplicar.
Isso deixa de valer no CP4, porque o contrato agora pede que duplicado
devolva 409 (CA-03) -- e um 409 no reenvio de rede seria um erro
mostrado a quem nao errou.

O cabecalho separa as duas coisas: "o mesmo pedido chegou duas vezes"
(reenvio, devolve a resposta anterior) e "dois pedidos diferentes para o
mesmo recurso" (conflito de verdade, 409).

Escopo da chave
---------------
`tenant_id` + `uid` + `operacao` + `recurso`. Os quatro juntos, nunca a
chave sozinha: assim a chave que um cliente escolheu nao pode colidir
com a de outra empresa, nem servir para uma operacao diferente daquela
em que foi usada. Uma chave reaproveitada noutro contexto simplesmente
nao e encontrada, e o pedido corre normalmente.

Mesma chave, corpo diferente
----------------------------
409. E quase sempre defeito de cliente -- a mesma chave reaproveitada
para outro conteudo -- e devolver a resposta antiga nesse caso faria o
chamador acreditar que gravou algo que nao gravou.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status

from app.db import colecao_do_tenant

COLECAO = "idempotencia"
CABECALHO = "Idempotency-Key"
JANELA = timedelta(hours=24)

TAMANHO_MAXIMO_CHAVE = 200


def _agora() -> datetime:
    return datetime.now(UTC)


def impressao_do_payload(payload: Any) -> str:
    """Resume o corpo normalizado em 16 hex.

    `sort_keys` e o que torna a comparacao justa: dois JSON com as
    mesmas chaves em ordem diferente sao o mesmo pedido, e seria
    absurdo devolver 409 por causa da ordem dos campos.

    `default=str` cobre Decimal e data, que nao sao serializaveis
    direto -- e preserva o texto exato, que e como esses valores
    trafegam no contrato.
    """
    texto = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def _id_do_registro(uid: str, operacao: str, recurso: str, chave: str) -> str:
    """Id do documento: o escopo inteiro, resumido.

    Vai resumido porque uid e chave sao escolhidos por terceiros e
    podem conter barra, que quebraria o caminho do documento.
    """
    bruto = f"{uid}|{operacao}|{recurso}|{chave}"
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()[:32]


def validar_chave(chave: str | None) -> str | None:
    """Recusa chave vazia ou absurdamente longa; ausencia e permitida."""
    if chave is None:
        return None
    limpa = chave.strip()
    if not limpa:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{CABECALHO} nao pode ser vazio.",
        )
    if len(limpa) > TAMANHO_MAXIMO_CHAVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{CABECALHO} acima de {TAMANHO_MAXIMO_CHAVE} caracteres.",
        )
    return limpa


def buscar(
    tenant_id: str,
    *,
    uid: str,
    operacao: str,
    recurso: str,
    chave: str,
    payload: Any,
) -> dict | None:
    """Devolve a resposta anterior, ou None se este pedido e novo.

    Levanta 409 quando a chave ja foi usada com outro corpo. Registro
    fora da janela de 24h e tratado como inexistente: o pedido corre de
    novo, o que e o comportamento certo para um reenvio tardio.
    """
    ref = (
        colecao_do_tenant(tenant_id, COLECAO)
        .document(_id_do_registro(uid, operacao, recurso, chave))
    )
    doc = ref.get()
    if not doc.exists:
        return None

    registro = doc.to_dict()

    expira_em = datetime.fromisoformat(registro["expira_em"])
    if _agora() >= expira_em:
        return None

    if registro["impressao_payload"] != impressao_do_payload(payload):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{CABECALHO} '{chave}' ja foi usado nesta operacao com outro "
                "conteudo. Use uma chave nova para um pedido diferente."
            ),
        )

    return registro


def guardar(
    tenant_id: str,
    *,
    uid: str,
    operacao: str,
    recurso: str,
    chave: str,
    payload: Any,
    resposta: Any,
    status_code: int,
) -> None:
    """Grava a resposta para que o reenvio a encontre."""
    agora = _agora()
    (
        colecao_do_tenant(tenant_id, COLECAO)
        .document(_id_do_registro(uid, operacao, recurso, chave))
        .set(
            {
                "chave": chave,
                "uid": uid,
                "operacao": operacao,
                "recurso": recurso,
                "impressao_payload": impressao_do_payload(payload),
                "resposta": json.loads(
                    json.dumps(resposta, default=str, ensure_ascii=False)
                ),
                "status_code": status_code,
                "criado_em": agora.isoformat(timespec="seconds"),
                "expira_em": (agora + JANELA).isoformat(timespec="seconds"),
            }
        )
    )
