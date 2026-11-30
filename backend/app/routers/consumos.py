"""Lancamentos mensais de consumo e seus resultados calculados.

Jornadas 2 e 3: registrar consumo validado e calcular a emissao com o
fator versionado da competencia.
"""

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from google.api_core.exceptions import AlreadyExists

from app.auth import Identidade, funcionario_atual
from app.db import colecao_do_tenant, em_transacao
from app.dominio.calculo import calcular, recalcular
from app.dominio.erros import ErroDeDominio
from app.dominio.numeros import como_texto
from app.dominio.revisoes import (
    ATIVO,
    CANCELADO,
    PRIMEIRA_REVISAO,
    LancamentoCancelado,
    MotivoObrigatorio,
    RevisaoDesatualizada,
    conferir_alteracao,
)
from app.models import (
    CancelamentoEntrada,
    Consumo,
    ConsumoEntrada,
    CorrecaoEntrada,
    Pagina,
    Revisao,
)
from app.services.autoria import marcar_atualizacao, marcar_criacao
from app.services.fatores import fator_da_versao, fator_para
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
from app.services.persistencia import (
    consumo_de_documento,
    documento_de_consumo,
    documento_de_revisao,
    id_da_revisao,
    resultado_de_consumo,
    revisao_de_documento,
)

router = APIRouter(prefix="/v1/consumos", tags=["consumos"])


def _chave_natural(entrada: ConsumoEntrada) -> str:
    """Identificador deterministico de um lancamento.

    Uma unidade so tem um lancamento por fonte por competencia. Derivar
    o id dessa chave faz o reenvio do mesmo pedido sobrescrever em vez de
    duplicar -- idempotencia sem tabela de controle. Ver ADR-006.
    """
    return f"{entrada.unidade_id}_{entrada.competencia}_{entrada.fonte_id}"


def _erro_422(erro: ErroDeDominio) -> HTTPException:
    return HTTPException(
         status_code=422,
        detail=erro.mensagem(),
    )


def _conferir_que_aceita_lancamento(unidade: dict, fonte_id: str) -> None:
    """Bloqueia lancamento novo em loja desativada (CA-01 da #48).

    409 e nao 422: o corpo do pedido esta correto, o que nao esta e o
    estado do cadastro. 422 diria ao usuario que ele digitou algo
    errado, e ele nao digitou.

    Desativar nao apaga historico: os lancamentos antigos continuam
    sendo lidos, recalculados e somados nos totais. O que a desativacao
    impede e o que vem depois dela.
    """
    if not unidade.get("ativa", True):
        raise HTTPException(
            status_code=409,
            detail=(
                f"A unidade '{unidade.get('codigo', '')}' esta desativada e "
                "nao aceita lancamento novo. O historico dela continua "
                "disponivel."
            ),
        )

    # fontes_esperadas vazia nao bloqueia nada: ha unidades cadastradas
    # antes deste campo existir, e recusar o lancamento delas seria
    # transformar uma melhoria de cadastro numa parada de operacao.
    esperadas = unidade.get("fontes_esperadas") or []
    if esperadas and fonte_id not in esperadas:
        raise HTTPException(
            status_code=409,
            detail=(
                f"A fonte '{fonte_id}' nao esta entre as fontes esperadas "
                f"desta unidade ({', '.join(sorted(esperadas))}). Ajuste o "
                "cadastro em PATCH /v1/unidades/{id} antes de lancar."
            ),
        )


@router.get("", response_model=Pagina[Consumo])
def listar(
    competencia: str | None = Query(default=None),
    unidade_id: str | None = Query(default=None),
    limite: int = Query(default=LIMITE_PADRAO, ge=1, le=LIMITE_MAXIMO),
    cursor: str | None = Query(default=None, description="proximo_cursor da pagina anterior"),
    identidade: Identidade = Depends(funcionario_atual),
) -> Pagina[Consumo]:
    from google.cloud.firestore_v1.base_query import FieldFilter

    colecao = colecao_do_tenant(identidade.tenant_id, "consumos")
    consulta = colecao
    if competencia:
        consulta = consulta.where(filter=FieldFilter("competencia", "==", competencia))
    if unidade_id:
        consulta = consulta.where(filter=FieldFilter("unidade_id", "==", unidade_id))

    documentos, proximo = fatiar(colecao, consulta, cursor, limite)
    itens = [consumo_de_documento(d.id, d.to_dict()) for d in documentos]

    return Pagina(
        itens=itens,
        total_na_pagina=len(itens),
        limite=limite,
        proximo_cursor=proximo,
    )


@router.get("/{consumo_id}", response_model=Consumo)
def obter(
    consumo_id: str,
    identidade: Identidade = Depends(funcionario_atual),
) -> Consumo:
    doc = colecao_do_tenant(identidade.tenant_id, "consumos").document(consumo_id).get()
    if not doc.exists:
        # 404 e nao 403: quem pergunta por um lancamento de outra empresa
        # recebe a mesma resposta de quem pergunta por um inexistente.
        # Distinguir os dois casos revelaria quais ids existem por ai.
        raise HTTPException(status_code=404, detail="Consumo nao encontrado.")
    return consumo_de_documento(doc.id, doc.to_dict())


@router.post(
    "",
    response_model=Consumo,
    status_code=201,
    responses={409: {"description": "Ja existe lancamento para unidade/competencia/fonte"}},
    summary="Cria um lancamento (revisao 1)",
    description=(
        "Cria a revisao 1, com status `ativo`. Se ja existe lancamento "
        "para a mesma unidade, competencia e fonte -- ativo ou "
        "cancelado --, devolve 409: para mudar um lancamento existente, "
        "use /corrigir. Um cancelado mantem a chave reservada."
    ),
)
def criar(
    entrada: ConsumoEntrada,
    resposta: Response,
    identidade: Identidade = Depends(funcionario_atual),
    idempotency_key: str | None = Header(default=None, alias=CABECALHO),
) -> Consumo:
    corpo = entrada.model_dump(mode="json")
    doc_id = _chave_natural(entrada)

    chave = validar_chave(idempotency_key)
    if chave:
        anterior = buscar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="criar_consumo",
            recurso=doc_id,
            chave=chave,
            payload=corpo,
        )
        if anterior:
            resposta.status_code = anterior["status_code"]
            return Consumo(**anterior["resposta"])

    unidade = (
        colecao_do_tenant(identidade.tenant_id, "unidades")
        .document(entrada.unidade_id)
        .get()
    )
    if not unidade.exists:
        raise HTTPException(status_code=404, detail="Unidade nao encontrada.")

    _conferir_que_aceita_lancamento(unidade.to_dict(), entrada.fonte_id)

    try:
        fator = fator_para(entrada.fonte_id, entrada.competencia)
        resultado = calcular(entrada.quantidade, entrada.unidade_medida, fator)
    except ErroDeDominio as erro:
        raise _erro_422(erro) from erro

    dados = marcar_criacao(documento_de_consumo(entrada, resultado), identidade.uid)
    dados["status"] = ATIVO
    dados["revisao_atual"] = PRIMEIRA_REVISAO

    revisao = documento_de_revisao(
        dados,
        numero=PRIMEIRA_REVISAO,
        tipo="criacao",
        status=ATIVO,
        motivo=None,
        uid=identidade.uid,
        instante=dados["criado_em"],
    )

    ref = colecao_do_tenant(identidade.tenant_id, "consumos").document(doc_id)

    def gravar(transacao):
        # create, e nao set: a chave natural ja existir -- mesmo que o
        # lancamento esteja cancelado -- tem de falhar. E essa falha que
        # vira o 409, sem janela entre "conferir se existe" e "gravar".
        transacao.create(ref, dados)
        transacao.set(
            ref.collection("revisoes").document(id_da_revisao(PRIMEIRA_REVISAO)),
            revisao,
        )

    try:
        em_transacao(gravar)
    except AlreadyExists as erro:
        existente = ref.get().to_dict() or {}
        situacao = (
            " Ele esta cancelado, e a combinacao continua reservada."
            if existente.get("status") == "cancelado"
            else " Para mudar o valor, use POST /v1/consumos/{id}/corrigir."
        )
        raise HTTPException(
            status_code=409,
            detail=(
                "Ja existe lancamento desta unidade para esta fonte nesta "
                f"competencia (id '{doc_id}').{situacao}"
            ),
        ) from erro

    criado = consumo_de_documento(doc_id, dados)

    if chave:
        guardar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="criar_consumo",
            recurso=doc_id,
            chave=chave,
            payload=corpo,
            resposta=criado.model_dump(mode="json"),
            status_code=201,
        )

    return criado


@router.put(
    "",
    response_model=Consumo,
    deprecated=True,
    summary="[Obsoleto] Grava ou sobrescreve um lancamento",
)
def registrar(
    entrada: ConsumoEntrada,
    identidade: Identidade = Depends(funcionario_atual),
    idempotency_key: str | None = Header(default=None, alias=CABECALHO),
) -> Consumo:
    """Grava ou atualiza um lancamento, ja calculado.

    PUT e nao POST porque a operacao e idempotente: o mesmo pedido
    repetido leva ao mesmo estado, sem lancamento duplicado.
    """
    corpo = entrada.model_dump(mode="json")
    chave = validar_chave(idempotency_key)
    if chave:
        anterior = buscar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="registrar_consumo",
            recurso=_chave_natural(entrada),
            chave=chave,
            payload=corpo,
        )
        if anterior:
            return Consumo(**anterior["resposta"])

    unidade = (
        colecao_do_tenant(identidade.tenant_id, "unidades")
        .document(entrada.unidade_id)
        .get()
    )
    if not unidade.exists:
        raise HTTPException(status_code=404, detail="Unidade nao encontrada.")

    _conferir_que_aceita_lancamento(unidade.to_dict(), entrada.fonte_id)

    try:
        fator = fator_para(entrada.fonte_id, entrada.competencia)
        resultado = calcular(entrada.quantidade, entrada.unidade_medida, fator)
    except ErroDeDominio as erro:
        raise _erro_422(erro) from erro

    doc_id = _chave_natural(entrada)
    ref = colecao_do_tenant(identidade.tenant_id, "consumos").document(doc_id)

    # Le o anterior antes de sobrescrever. `set` substitui o documento
    # inteiro, entao sem isto a primeira correcao apagaria a autoria
    # original e o lancamento passaria a parecer criado por quem
    # corrigiu -- exatamente o que o CA-01 quer evitar.
    anterior = ref.get()
    dados = marcar_atualizacao(
        documento_de_consumo(entrada, resultado),
        identidade.uid,
        anterior.to_dict() if anterior.exists else None,
    )
    ref.set(dados)

    gravado = consumo_de_documento(doc_id, dados)

    if chave:
        guardar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="registrar_consumo",
            recurso=doc_id,
            chave=chave,
            payload=corpo,
            resposta=gravado.model_dump(mode="json"),
            status_code=200,
        )

    return gravado


def _buscar_consumo(tenant_id: str, consumo_id: str):
    """Ref e snapshot do lancamento, ou 404.

    Busca sob o caminho do tenant de quem chama: lancamento de outra
    empresa responde igual a lancamento inexistente.
    """
    ref = colecao_do_tenant(tenant_id, "consumos").document(consumo_id)
    doc = ref.get()
    if not doc.exists:
        raise HTTPException(status_code=404, detail="Consumo nao encontrado.")
    return ref, doc


@router.get(
    "/{consumo_id}/revisoes",
    response_model=Pagina[Revisao],
    summary="Historico de revisoes do lancamento",
    description=(
        "Da revisao 1 em diante, em ordem. Cada revisao traz o lancamento "
        "inteiro como estava naquele momento, inclusive fator e versao, "
        "com motivo, autor e data."
    ),
)
def listar_revisoes(
    consumo_id: str,
    limite: int = Query(default=LIMITE_PADRAO, ge=1, le=LIMITE_MAXIMO),
    cursor: str | None = Query(default=None),
    identidade: Identidade = Depends(funcionario_atual),
) -> Pagina[Revisao]:
    ref, _ = _buscar_consumo(identidade.tenant_id, consumo_id)
    colecao = ref.collection("revisoes")
    documentos, proximo = fatiar(colecao, colecao, cursor, limite)
    itens = [revisao_de_documento(d.to_dict()) for d in documentos]
    return Pagina(
        itens=itens,
        total_na_pagina=len(itens),
        limite=limite,
        proximo_cursor=proximo,
    )


def _erro_de_alteracao(erro: ErroDeDominio) -> HTTPException:
    """Traduz a recusa de uma alteracao em HTTP.

    Motivo vazio e erro de preenchimento: 422. Cancelado e revisao
    desatualizada sao conflito com o estado gravado: 409 -- o pedido
    em si estava bem formado.
    """
    if isinstance(erro, MotivoObrigatorio):
        return HTTPException(status_code=422, detail=erro.mensagem())
    if isinstance(erro, (LancamentoCancelado, RevisaoDesatualizada)):
        return HTTPException(status_code=409, detail=erro.mensagem())
    return _erro_422(erro)


@router.post(
    "/{consumo_id}/corrigir",
    response_model=Consumo,
    responses={
        409: {"description": "Revisao desatualizada ou lancamento cancelado"},
    },
    summary="Correcao retroativa: grava a revisao seguinte",
    description=(
        "Exige `motivo` e `revisao_base`. Na mesma transacao: se a "
        "revisao atual nao for a `revisao_base`, devolve 409; senao "
        "grava a revisao N+1, imutavel, e atualiza o lancamento. Usa a "
        "mesma versao de fator da revisao atual -- a correcao muda a "
        "quantidade, nao a metodologia."
    ),
)
def corrigir(
    consumo_id: str,
    entrada: CorrecaoEntrada,
    identidade: Identidade = Depends(funcionario_atual),
    idempotency_key: str | None = Header(default=None, alias=CABECALHO),
) -> Consumo:
    corpo = entrada.model_dump(mode="json")

    chave = validar_chave(idempotency_key)
    if chave:
        anterior = buscar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="corrigir_consumo",
            recurso=consumo_id,
            chave=chave,
            payload=corpo,
        )
        if anterior:
            return Consumo(**anterior["resposta"])

    ref, doc = _buscar_consumo(identidade.tenant_id, consumo_id)
    gravado = doc.to_dict()

    # Calculo fora da transacao: depende so do que nao muda entre
    # revisoes (fonte e versao de fator ficam fixas). Dentro da
    # transacao fica so o que precisa ser decidido sobre o valor atual.
    try:
        fator = fator_da_versao(gravado["fonte_id"], gravado["fator_versao"])
        resultado = calcular(entrada.quantidade, entrada.unidade_medida, fator)
    except ErroDeDominio as erro:
        raise _erro_422(erro) from erro

    def gravar(transacao):
        atual = ref.get(transaction=transacao).to_dict()

        nova = conferir_alteracao(
            status_atual=atual.get("status", ATIVO),
            revisao_atual=atual.get("revisao_atual", PRIMEIRA_REVISAO),
            revisao_base=entrada.revisao_base,
            motivo=entrada.motivo,
        )

        dados = marcar_atualizacao(
            {
                **atual,
                "quantidade_informada": como_texto(resultado.quantidade_informada),
                "unidade_informada": resultado.unidade_informada,
                "quantidade_convertida": como_texto(resultado.quantidade_convertida),
                "unidade_base": resultado.unidade_base,
                "fator_valor": como_texto(resultado.fator_valor),
                "emissao_kg_co2e": como_texto(resultado.emissao_kg_co2e),
                "revisao_atual": nova,
            },
            identidade.uid,
            atual,
        )

        # create na revisao: se o numero ja existir, algo deu muito
        # errado, e falhar e melhor que reescrever historico.
        transacao.create(
            ref.collection("revisoes").document(id_da_revisao(nova)),
            documento_de_revisao(
                dados,
                numero=nova,
                tipo="correcao",
                status=ATIVO,
                motivo=entrada.motivo,
                uid=identidade.uid,
                instante=dados["atualizado_em"],
            ),
        )
        transacao.set(ref, dados)
        return dados

    try:
        dados = em_transacao(gravar)
    except ErroDeDominio as erro:
        raise _erro_de_alteracao(erro) from erro

    corrigido = consumo_de_documento(consumo_id, dados)

    if chave:
        guardar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="corrigir_consumo",
            recurso=consumo_id,
            chave=chave,
            payload=corpo,
            resposta=corrigido.model_dump(mode="json"),
            status_code=200,
        )

    return corrigido


@router.post(
    "/{consumo_id}/cancelar",
    response_model=Consumo,
    responses={409: {"description": "Revisao desatualizada ou ja cancelado"}},
    summary="Cancelamento logico",
    description=(
        "Exige `motivo` e `revisao_base`. Grava a revisao N+1 com status "
        "`cancelado`; nada e apagado. Cancelado nao volta a ser ativo nem "
        "aceita correcao, e a combinacao unidade/competencia/fonte fica "
        "reservada: um POST novo para ela da 409."
    ),
)
def cancelar(
    consumo_id: str,
    entrada: CancelamentoEntrada,
    identidade: Identidade = Depends(funcionario_atual),
    idempotency_key: str | None = Header(default=None, alias=CABECALHO),
) -> Consumo:
    corpo = entrada.model_dump(mode="json")

    chave = validar_chave(idempotency_key)
    if chave:
        anterior = buscar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="cancelar_consumo",
            recurso=consumo_id,
            chave=chave,
            payload=corpo,
        )
        if anterior:
            return Consumo(**anterior["resposta"])

    ref, _ = _buscar_consumo(identidade.tenant_id, consumo_id)

    def gravar(transacao):
        atual = ref.get(transaction=transacao).to_dict()

        nova = conferir_alteracao(
            status_atual=atual.get("status", ATIVO),
            revisao_atual=atual.get("revisao_atual", PRIMEIRA_REVISAO),
            revisao_base=entrada.revisao_base,
            motivo=entrada.motivo,
        )

        # Os numeros nao mudam: a revisao de cancelamento guarda o que
        # foi cancelado. Quem ler o historico ve exatamente o valor que
        # deixou de contar.
        dados = marcar_atualizacao(
            {**atual, "status": CANCELADO, "revisao_atual": nova},
            identidade.uid,
            atual,
        )

        transacao.create(
            ref.collection("revisoes").document(id_da_revisao(nova)),
            documento_de_revisao(
                dados,
                numero=nova,
                tipo="cancelamento",
                status=CANCELADO,
                motivo=entrada.motivo,
                uid=identidade.uid,
                instante=dados["atualizado_em"],
            ),
        )
        transacao.set(ref, dados)
        return dados

    try:
        dados = em_transacao(gravar)
    except ErroDeDominio as erro:
        raise _erro_de_alteracao(erro) from erro

    cancelado = consumo_de_documento(consumo_id, dados)

    if chave:
        guardar_idempotente(
            identidade.tenant_id,
            uid=identidade.uid,
            operacao="cancelar_consumo",
            recurso=consumo_id,
            chave=chave,
            payload=corpo,
            resposta=cancelado.model_dump(mode="json"),
            status_code=200,
        )

    return cancelado


@router.post(
    "/{consumo_id}/recalculo",
    response_model=Consumo | Revisao,
    summary="Refaz a conta e confere contra o gravado",
    description=(
        "Sem `revisao`: confere o lancamento atual e devolve o Consumo. "
        "Com `revisao=N`: confere aquela revisao historica -- inclusive "
        "anterior a uma correcao ou a um cancelamento -- e devolve a "
        "Revisao. Usa sempre a versao de fator registrada; divergencia "
        "e defeito do motor e responde 500."
    ),
)
def conferir_recalculo(
    consumo_id: str,
    revisao: int | None = Query(default=None, ge=1),
    identidade: Identidade = Depends(funcionario_atual),
) -> Consumo | Revisao:
    """Prova executavel de que o numero e reproduzivel.

    Mesmo que uma versao nova de fatores tenha sido publicada, usa a
    versao que o lancamento (ou a revisao) registrou. O valor tem de
    bater com o guardado -- se divergir, ha defeito no motor de calculo,
    e 500 e a resposta certa porque o erro e nosso, nao de quem chamou.
    """
    ref, doc = _buscar_consumo(identidade.tenant_id, consumo_id)

    if revisao is None:
        alvo = consumo_de_documento(doc.id, doc.to_dict())
    else:
        rev_doc = ref.collection("revisoes").document(id_da_revisao(revisao)).get()
        if not rev_doc.exists:
            raise HTTPException(
                status_code=404, detail=f"Revisao {revisao} nao encontrada."
            )
        alvo = revisao_de_documento(rev_doc.to_dict())

    gravado = resultado_de_consumo(alvo)

    try:
        fator = fator_da_versao(doc.to_dict()["fonte_id"], gravado.fator_versao)
        refeito = recalcular(gravado, fator)
    except ErroDeDominio as erro:
        raise _erro_422(erro) from erro

    if refeito.emissao_kg_co2e != gravado.emissao_kg_co2e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                f"Recalculo divergiu do valor gravado: {refeito.emissao_kg_co2e} "
                f"contra {gravado.emissao_kg_co2e}."
            ),
        )

    return alvo
