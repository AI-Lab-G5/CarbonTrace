"""Unidades da rede: lojas, filiais e franquias. Jornada 1."""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response

from app.auth import Identidade, funcionario_atual
from app.db import colecao_do_tenant
from app.models import Pagina, Unidade, UnidadeAlteracao, UnidadeEntrada
from app.services.autoria import marcar_atualizacao, marcar_criacao
from app.services.codigos import liberar, reservar
from app.services.idempotencia import (
    CABECALHO,
    validar_chave,
)
from app.services.idempotencia import (
    buscar as buscar_idempotente,
)
from app.services.idempotencia import (
    guardar as guardar_idempotente,
)
from app.services.paginacao import LIMITE_MAXIMO, LIMITE_PADRAO, fatiar

router = APIRouter(prefix="/v1/unidades", tags=["unidades"])


@router.get("", response_model=Pagina[Unidade])
def listar(
    limite: int = Query(default=LIMITE_PADRAO, ge=1, le=LIMITE_MAXIMO),
    cursor: str | None = Query(default=None, description="proximo_cursor da pagina anterior"),
    identidade: Identidade = Depends(funcionario_atual),
) -> Pagina[Unidade]:
    colecao = colecao_do_tenant(identidade.tenant_id, "unidades")
    documentos, proximo = fatiar(colecao, colecao, cursor, limite)

    return Pagina(
        itens=[Unidade(id=d.id, **d.to_dict()) for d in documentos],
        total_na_pagina=len(documentos),
        limite=limite,
        proximo_cursor=proximo,
    )


@router.get("/{unidade_id}", response_model=Unidade)
def obter(
    unidade_id: str,
    identidade: Identidade = Depends(funcionario_atual),
) -> Unidade:
    doc = colecao_do_tenant(identidade.tenant_id, "unidades").document(unidade_id).get()
    if not doc.exists:
        # 404 e nao 403 de proposito: ver nota em consumos.py.
        raise HTTPException(status_code=404, detail="Unidade nao encontrada.")
    return Unidade(id=doc.id, **doc.to_dict())


@router.post("", response_model=Unidade, status_code=201)
def criar(
    entrada: UnidadeEntrada,
    resposta: Response,
    identidade: Identidade = Depends(funcionario_atual),
    idempotency_key: str | None = Header(default=None, alias=CABECALHO),
) -> Unidade:
    corpo = entrada.model_dump()

    chave = validar_chave(idempotency_key)
    if chave:
        anterior = buscar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="criar_unidade",
            recurso=corpo["codigo"],
            chave=chave,
            payload=corpo,
        )
        if anterior:
            resposta.status_code = anterior["status_code"]
            return Unidade(**anterior["resposta"])

    # UnidadeEntrada nao tem campos de autoria, entao nao ha o que
    # descartar: quem grava e quem o token diz, e so.
    dados = dict(corpo)
    dados = marcar_criacao(dados, identidade.uid)

    ref = colecao_do_tenant(identidade.tenant_id, "unidades").document()

    # Reserva antes de gravar: se o codigo ja esta em uso, nenhuma
    # unidade orfa fica para tras. Se a gravacao falhar depois, o codigo
    # volta para o pool.
    reservar(identidade.tenant_id, dados["codigo"], ref.id)
    try:
        ref.set(dados)
    except Exception:
        liberar(identidade.tenant_id, dados["codigo"])
        raise

    criada = Unidade(id=ref.id, **dados)

    if chave:
        guardar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="criar_unidade",
            recurso=corpo["codigo"],
            chave=chave,
            payload=corpo,
            resposta=criada.model_dump(mode="json"),
            status_code=201,
        )

    return criada


@router.patch(
    "/{unidade_id}",
    response_model=Unidade,
    summary="Altera campos da unidade ou a desativa",
    description=(
        "Alteracao parcial: o que nao vier no corpo fica como esta. "
        "Desativar (`ativa: false`) bloqueia lancamento novo mas preserva "
        "todo o historico, inclusive nos totais ja publicados. O codigo "
        "nao e alteravel aqui."
    ),
)
def alterar(
    unidade_id: str,
    alteracao: UnidadeAlteracao,
    identidade: Identidade = Depends(funcionario_atual),
) -> Unidade:
    ref = colecao_do_tenant(identidade.tenant_id, "unidades").document(unidade_id)
    doc = ref.get()
    if not doc.exists:
        raise HTTPException(status_code=404, detail="Unidade nao encontrada.")

    anterior = doc.to_dict()

    # Campo ausente chega aqui como None, e exclude_none e o que impede
    # esse None de apagar o valor gravado -- e o que faz o PATCH ser
    # PATCH. exclude_unset fica junto por cautela: tira tambem o que o
    # cliente nao mandou mesmo quando um campo ganhar default diferente
    # de None no futuro. (Consequencia aceita: mandar null explicito nao
    # limpa um campo. Nenhum campo daqui deve poder ser limpo.)
    mudancas = alteracao.model_dump(exclude_unset=True, exclude_none=True)
    if not mudancas:
        raise HTTPException(
            status_code=422, detail="Nenhum campo informado para alteracao."
        )

    dados = marcar_atualizacao({**anterior, **mudancas}, identidade.uid, anterior)
    ref.set(dados)
    return Unidade(id=unidade_id, **dados)
