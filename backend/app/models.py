"""Contratos de entrada e saida da API.

Quantidades e fatores trafegam como texto. Pydantic ja serializa Decimal
como string em JSON; na entrada, o validador recusa numero decimal para
que o front nao mande 0.30000000000000004 sem perceber.
"""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, field_validator

from app.dominio.competencia import validar as validar_competencia
from app.dominio.erros import CompetenciaInvalida
from app.dominio.numeros import ValorNaoDecimal, para_decimal

Escopo = Literal["1", "2"]

# As quatro fontes aprovadas do catalogo (CA-01 da #48). Fechado de
# proposito: se cada empresa inventasse fontes proprias, nenhum
# inventario seria comparavel com outro -- e comparabilidade e metade
# do valor de um inventario de emissoes.
FonteAprovada = Literal["eletricidade", "diesel", "gasolina", "glp"]
FONTES_APROVADAS = ("eletricidade", "diesel", "gasolina", "glp")
StatusFator = Literal["preliminar", "vigente", "substituido"]
StatusLancamento = Literal["ativo", "cancelado"]
TipoRevisao = Literal["criacao", "correcao", "cancelamento"]


def _decimal_de_texto(valor: object) -> object:
    """Converte texto em Decimal, recusando float.

    Devolve ValueError para o Pydantic transformar em 422 com o caminho
    do campo -- mensagem util para o front saber onde errou.
    """
    try:
        return para_decimal(valor, campo="quantidade")
    except ValorNaoDecimal as erro:
        raise ValueError(str(erro)) from erro


Quantidade = Annotated[Decimal, BeforeValidator(_decimal_de_texto)]


class Autoria(BaseModel):
    """Quem gravou e quando (CA-01).

    Preenchido pelo servidor a partir da claim do token. O que o cliente
    mandar nesses campos e descartado: autoria declarada pelo proprio
    cliente nao prova nada.
    """

    criado_por_uid: str | None = None
    criado_em: str | None = Field(default=None, description="ISO 8601 UTC")
    atualizado_por_uid: str | None = None
    atualizado_em: str | None = Field(default=None, description="ISO 8601 UTC")


class Unidade(Autoria):
    """Uma loja, filial ou franquia da rede."""

    id: str | None = None
    codigo: str | None = Field(
        default=None,
        max_length=40,
        description=(
            "Identificador da loja dentro da empresa, unico por empresa. "
            "Opcional na LEITURA porque ha unidades cadastradas antes "
            "deste campo existir; obrigatorio ao criar."
        ),
    )
    nome: str = Field(min_length=1, max_length=120)
    cidade: str = Field(min_length=1, max_length=120)
    uf: str = Field(min_length=2, max_length=2)
    ativa: bool = Field(
        default=True,
        description=(
            "Loja desativada nao aceita lancamento novo, mas continua nos "
            "totais historicos: desativar nao apaga o que ja aconteceu."
        ),
    )
    fontes_esperadas: list[FonteAprovada] = Field(
        default_factory=list,
        description=(
            "O que esta loja deveria lancar todo mes. E o que permite "
            "distinguir 'nao lancou' de 'nao tinha o que lancar'."
        ),
    )

    @field_validator("fontes_esperadas")
    @classmethod
    def fontes_sem_repeticao(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("Fonte repetida em fontes_esperadas.")
        return v

    @field_validator("uf")
    @classmethod
    def uf_maiuscula(cls, v: str) -> str:
        return v.upper()

    @field_validator("nome", "cidade")
    @classmethod
    def sem_espaco_sobrando(cls, v: str) -> str:
        limpo = v.strip()
        if not limpo:
            raise ValueError("Campo nao pode ser so espaco.")
        return limpo


class EmpresaEntrada(BaseModel):
    """Cadastro de empresa. O codigo e a identidade dela no sistema."""

    codigo: str = Field(
        min_length=3,
        max_length=40,
        description="Minusculas, digitos e hifen. Unico: duplicado da 409.",
    )
    nome: str = Field(min_length=1, max_length=120)

    @field_validator("codigo")
    @classmethod
    def codigo_valido(cls, v: str) -> str:
        from app.services.empresas import validar_codigo

        return validar_codigo(v)

    @field_validator("nome")
    @classmethod
    def nome_nao_vazio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Nome nao pode ser so espaco.")
        return v.strip()


class Empresa(Autoria):
    codigo: str
    nome: str


class UnidadeEntrada(BaseModel):
    """O que se envia para criar uma unidade.

    Separado da `Unidade` de leitura por um motivo pratico: aqui o
    codigo e obrigatorio, porque sem ele nao ha unicidade nem desempate
    de ranking; na leitura ele e opcional, porque existem unidades
    gravadas antes deste campo existir e elas precisam continuar
    legiveis. Um modelo so nao consegue ser as duas coisas.

    Tambem evita que autoria enviada pelo cliente chegue perto do banco:
    os campos simplesmente nao existem aqui.
    """

    codigo: str = Field(min_length=1, max_length=40)
    nome: str = Field(min_length=1, max_length=120)
    cidade: str = Field(min_length=1, max_length=120)
    uf: str = Field(min_length=2, max_length=2)
    ativa: bool = True
    fontes_esperadas: list[FonteAprovada] = Field(default_factory=list)

    @field_validator("codigo")
    @classmethod
    def codigo_normalizado(cls, v: str) -> str:
        limpo = v.strip().casefold()
        if not limpo:
            raise ValueError("Codigo nao pode ser so espaco.")
        if "/" in limpo:
            raise ValueError("Codigo nao pode conter barra.")
        return limpo

    @field_validator("uf")
    @classmethod
    def uf_maiuscula(cls, v: str) -> str:
        return v.upper()

    @field_validator("nome", "cidade")
    @classmethod
    def sem_espaco_sobrando(cls, v: str) -> str:
        limpo = v.strip()
        if not limpo:
            raise ValueError("Campo nao pode ser so espaco.")
        return limpo

    @field_validator("fontes_esperadas")
    @classmethod
    def fontes_sem_repeticao(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("Fonte repetida em fontes_esperadas.")
        return v


class UnidadeAlteracao(BaseModel):
    """Alteracao parcial de uma unidade (PATCH).

    Todo campo e opcional: o que nao vier no corpo fica como esta. Isso
    e o que distingue PATCH de PUT, e e o que permite desativar uma loja
    sem reenviar nome, cidade e UF -- e sem risco de apagar um deles por
    esquecimento.

    `codigo` nao esta aqui: trocar o codigo de uma loja que ja tem
    lancamentos quebraria a leitura do historico de quem usa o codigo
    para se orientar. Se for preciso, e um caso a tratar a parte.
    """

    nome: str | None = Field(default=None, min_length=1, max_length=120)
    cidade: str | None = Field(default=None, min_length=1, max_length=120)
    uf: str | None = Field(default=None, min_length=2, max_length=2)
    ativa: bool | None = None
    fontes_esperadas: list[FonteAprovada] | None = None

    @field_validator("uf")
    @classmethod
    def uf_maiuscula(cls, v: str | None) -> str | None:
        return v.upper() if v else v

    @field_validator("nome", "cidade")
    @classmethod
    def sem_espaco_sobrando(cls, v: str | None) -> str | None:
        if v is None:
            return v
        limpo = v.strip()
        if not limpo:
            raise ValueError("Campo nao pode ser so espaco.")
        return limpo

    @field_validator("fontes_esperadas")
    @classmethod
    def fontes_sem_repeticao(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and len(set(v)) != len(v):
            raise ValueError("Fonte repetida em fontes_esperadas.")
        return v


class ConsumoEntrada(BaseModel):
    """Lancamento mensal de uma fonte numa unidade."""

    unidade_id: str = Field(min_length=1)
    competencia: str = Field(description="Mes de referencia, formato AAAA-MM")
    fonte_id: str = Field(min_length=1)
    quantidade: Quantidade = Field(description="Texto, ex.: \"1500.5\"")
    unidade_medida: str = Field(min_length=1, max_length=10)

    @field_validator("competencia")
    @classmethod
    def competencia_valida(cls, v: str) -> str:
        try:
            return validar_competencia(v)
        except CompetenciaInvalida as erro:
            raise ValueError(erro.mensagem()) from erro



class _AlteracaoDeLancamento(BaseModel):
    """O que toda alteracao de lancamento exige: motivo e revisao_base."""

    motivo: str = Field(
        min_length=1,
        max_length=500,
        description="Fica registrado na revisao. Obrigatorio.",
    )
    revisao_base: int = Field(
        ge=1,
        description=(
            "A revisao sobre a qual esta alteracao foi feita -- o "
            "`revisao_atual` que a tela tinha. Se outra pessoa alterou "
            "antes, a resposta e 409."
        ),
    )

    @field_validator("motivo")
    @classmethod
    def motivo_nao_vazio(cls, v: str) -> str:
        limpo = v.strip()
        if not limpo:
            raise ValueError("Motivo nao pode ser so espaco.")
        return limpo


class CorrecaoEntrada(_AlteracaoDeLancamento):
    """Correcao retroativa: nova quantidade e unidade de medida."""

    quantidade: Quantidade = Field(description="Texto, ex.: \"1500.5\"")
    unidade_medida: str = Field(min_length=1, max_length=10)


class CancelamentoEntrada(_AlteracaoDeLancamento):
    """Cancelamento logico: so motivo e revisao_base."""


class Consumo(Autoria):
    """Lancamento ja calculado e persistido.

    Guarda a versao e o valor do fator aplicado. E o que permite
    recalcular o periodo depois, com o fator da epoca, e obter o
    mesmo numero.
    """

    id: str
    unidade_id: str
    competencia: str
    fonte_id: str
    quantidade_informada: Decimal
    unidade_informada: str
    quantidade_convertida: Decimal
    unidade_base: str
    fator_versao: str
    fator_valor: Decimal
    emissao_kg_co2e: Decimal
    escopo: Escopo
    # Default para lancamentos gravados antes das revisoes existirem:
    # eles sao, por definicao, a primeira e unica versao, e ativos.
    status: StatusLancamento = "ativo"
    revisao_atual: int = Field(
        default=1,
        description="Numero da revisao vigente. Mande-o como revisao_base ao alterar.",
    )


class Revisao(BaseModel):
    """Uma versao imutavel de um lancamento.

    Guarda o lancamento inteiro como estava naquela revisao -- numeros,
    fator, versao do fator --, e nao so o que mudou. E o que permite
    recalcular uma revisao antiga sem reconstruir nada.
    """

    revisao: int
    tipo: TipoRevisao
    status: StatusLancamento
    motivo: str | None = None
    quantidade_informada: Decimal
    unidade_informada: str
    quantidade_convertida: Decimal
    unidade_base: str
    fator_versao: str
    fator_valor: Decimal
    emissao_kg_co2e: Decimal
    escopo: Escopo
    registrado_por_uid: str
    registrado_em: str = Field(description="ISO 8601 UTC")


class Fator(BaseModel):
    """Fator de conversao de uma fonte de emissao."""

    fonte_id: str
    nome: str
    escopo: Escopo
    unidade_base: str
    unidades_aceitas: list[str]
    kg_co2e_por_unidade: Decimal
    teto_mensal: Decimal = Field(
        description=(
            "Quantidade maxima aceita num lancamento mensal, na unidade "
            "base. Conferido DEPOIS da conversao de unidade: 1001 MWh sao "
            "comparados como 1.001.000 kWh. Valores vigentes: eletricidade "
            "1000000 kWh, diesel 200000 L, gasolina 100000 L, GLP 50000 kg. "
            "E um filtro contra erro de digitacao, nao um limite de "
            "negocio; o valor vem do catalogo e muda publicando versao nova."
        )
    )
    fonte_referencia: str
    status: StatusFator


class VersaoFatores(BaseModel):
    """Conjunto imutavel de fatores, identificado por versao."""

    versao: str
    vigencia_inicio: str
    vigencia_fim: str | None = None
    publicado_em: str
    status: StatusFator
    fatores: list[Fator]


class LinhaConsolidado(BaseModel):
    unidade_id: str
    unidade_nome: str
    emissao_kg_co2e: Decimal


class Consolidado(BaseModel):
    """Agregado da rede numa competencia."""

    competencia: str
    total_kg_co2e: Decimal
    mediana_kg_co2e: Decimal
    por_unidade: list[LinhaConsolidado]


class TotalRegiaoSaida(BaseModel):
    regiao: str = Field(
        description=(
            "Macrorregiao do IBGE pela UF da unidade (CP4, #48), preservada "
            "no snapshot; '--' quando a UF esta ausente ou e desconhecida."
        )
    )
    emissao_kg_co2e: Decimal
    unidades: int


class TotalEscopoSaida(BaseModel):
    escopo: Escopo
    emissao_kg_co2e: Decimal


class LinhaUnidade(BaseModel):
    """Total de uma unidade dentro de um snapshot."""

    unidade_id: str
    codigo: str | None = None
    unidade_nome: str
    regiao: str = Field(description="Macrorregiao do IBGE; `--` para UF desconhecida")
    emissao_kg_co2e: Decimal
    fontes_lancadas: int
    unidade_ativa: bool
    pendencias: list[str] = Field(
        default_factory=list,
        description="Fontes esperadas sem lancamento valido na competencia",
    )
    parcial: bool = Field(
        default=False,
        description="Lancou parte das fontes esperadas, mas nao todas",
    )
    coleta_completa: bool = Field(
        default=False,
        description="Lancou todas as fontes esperadas; condicao para entrar na mediana",
    )
    fontes_esperadas: list[str] | None = Field(
        default=None,
        description="Fontes esperadas no cadastro na geracao; nulo em snapshot antigo",
    )
    fontes_faltantes: list[str] | None = Field(
        default=None,
        description="Pendencias de unidade ativa; nulo em snapshot antigo",
    )
    posicao: int | None = Field(
        description="Posicao no ranking, 1 = maior emissao; nulo para loja sem lancamento"
    )


class SnapshotResumo(BaseModel):
    """Cabecalho de um snapshot, sem as linhas por unidade."""

    id: str
    competencia: str
    versao: int
    gerado_em: str
    gerado_por_uid: str
    impressao_digital: str = Field(
        description=(
            "Resumo do conteudo. Gerar de novo a mesma competencia sem "
            "mudanca nos lancamentos devolve este mesmo snapshot."
        )
    )
    total_kg_co2e: Decimal
    unidades_no_total: int


class Snapshot(SnapshotResumo):
    """Snapshot com os totais por regiao e por escopo.

    As linhas por unidade nao vem aqui: ficam em
    GET /v1/snapshots/{id}/unidades, paginadas, para que uma rede grande
    nao devolva tudo numa resposta so.
    """

    por_regiao: list[TotalRegiaoSaida]
    por_escopo: list[TotalEscopoSaida]
    empresa_nome: str | None = None
    versoes_de_fator: list[str] = Field(
        default_factory=list,
        description="Versoes de fator usadas pelos lancamentos que contam",
    )
    unidades_pendentes: int | None = Field(
        default=None,
        description="Unidades ativas com fonte esperada sem lancamento; nulo em snapshot antigo",
    )
    regioes_disponiveis: list[str] | None = Field(
        default=None,
        description="Regioes presentes nas linhas, inclusive so com pendencias",
    )
    tem_fator_preliminar: bool = Field(
        default=False,
        description=(
            "Algum lancamento que conta usa fator ainda preliminar: o total "
            "pode mudar quando a versao definitiva for publicada."
        ),
    )


class GeracaoSnapshot(BaseModel):
    """Pedido de geracao de snapshot."""

    competencia: str = Field(description="Mes de referencia, formato AAAA-MM")

    @field_validator("competencia")
    @classmethod
    def competencia_valida(cls, v: str) -> str:
        try:
            return validar_competencia(v)
        except CompetenciaInvalida as erro:
            raise ValueError(erro.mensagem()) from erro


class SnapshotGerado(BaseModel):
    """Resposta da geracao.

    `criado=False` com 200 significa reenvio sem mudanca nos lancamentos:
    nenhuma versao nova nasceu e o snapshot devolvido e o que ja existia.
    """

    criado: bool
    snapshot: Snapshot


class LinhaComparacaoSaida(BaseModel):
    unidade_id: str
    codigo: str | None = None
    unidade_nome: str
    emissao_kg_co2e: Decimal
    desvio_percentual: Decimal = Field(description="Contra a mediana, em %")
    alerta: bool = Field(
        description="Verdadeiro so quando o desvio absoluto passa de 50%"
    )


class ComparacaoSaida(BaseModel):
    """Ranking e desvio contra a mediana (CA-06).

    `disponivel=False` nao e erro: a rede nao tem base de comparacao.
    O motivo acompanha para a tela poder explicar.
    """

    competencia: str
    snapshot_id: str
    disponivel: bool
    motivo: str | None = None
    mediana_kg_co2e: Decimal
    elegiveis: int
    linhas: list[LinhaComparacaoSaida]


class Pagina[T](BaseModel):
    """Uma fatia de uma listagem.

    Existe para que nenhuma rota de lista possa devolver um numero
    ilimitado de documentos. Uma rede grande com dois anos de historico
    tem dezenas de milhares de lancamentos; sem limite, a primeira
    chamada derruba o navegador e paga a leitura de todos eles no
    Firestore.

    O cursor e o id do ultimo item devolvido. Paginar por cursor, e nao
    por numero de pagina, e o que o Firestore faz bem -- e nao pula nem
    repete item quando alguem lanca um consumo entre uma pagina e outra.
    """

    itens: list[T]
    total_na_pagina: int
    limite: int
    proximo_cursor: str | None = Field(
        default=None,
        description="Passe em 'cursor' para a proxima pagina. Nulo no fim.",
    )


class Erro(BaseModel):
    """Resposta de erro da API.

    Formato unico para o front tratar todos os casos do mesmo jeito.
    """

    detalhe: str
    codigo: str
