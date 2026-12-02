"""Reserva de codigo unico de unidade dentro da empresa -- CA-01 da #48.

A unicidade nao e conferida com "busca antes de gravar": entre a busca e
a gravacao cabe outra requisicao com o mesmo codigo, e as duas passam.
Quem garante e o `create()` do Firestore, que falha se o documento ja
existe -- a checagem e a gravacao sao a mesma operacao, sem janela entre
elas. E o mesmo desenho ja usado para o codigo de empresa.

Por que uma colecao de reserva, e nao o codigo como id da unidade
-----------------------------------------------------------------
Usar o codigo como id do documento daria unicidade de graça, mas as
unidades ja existentes tem id aleatorio e os consumos apontam para ele.
Trocar o esquema de id quebraria todo o historico gravado. A reserva
resolve a unicidade sem tocar em quem ja existe.

Por que por empresa, e nao global
---------------------------------
A reserva mora sob `/tenants/{empresa}/`, entao "loja-01" na empresa A e
"loja-01" na empresa B convivem. Exigir unicidade global vazaria
informacao entre empresas: um 409 contaria que alguem, em algum lugar,
ja usa aquele codigo.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from google.api_core import exceptions as google_exceptions

from app.db import colecao_do_tenant

COLECAO = "indice_codigo_unidade"


def reservar(tenant_id: str, codigo: str, unidade_id: str) -> None:
    """Reserva o codigo para esta unidade. 409 se ja esta em uso."""
    try:
        colecao_do_tenant(tenant_id, COLECAO).document(codigo).create(
            {"unidade_id": unidade_id}
        )
    except google_exceptions.AlreadyExists as erro:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ja existe uma unidade com o codigo '{codigo}' nesta empresa.",
        ) from erro


def liberar(tenant_id: str, codigo: str) -> None:
    """Devolve o codigo ao pool.

    Usado quando a criacao da unidade falha depois da reserva: sem isso,
    um codigo ficaria reservado para uma unidade que nunca existiu, e
    ninguem mais poderia usa-lo.
    """
    colecao_do_tenant(tenant_id, COLECAO).document(codigo).delete()
