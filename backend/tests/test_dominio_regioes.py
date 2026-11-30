"""UF para macrorregiao do IBGE -- CA-04 da #48."""

import pytest

from app.dominio.regioes import (
    _REGIAO_DA_UF,
    CENTRO_OESTE,
    NORDESTE,
    NORTE,
    SEM_REGIAO,
    SUDESTE,
    SUL,
    regiao_da_uf,
    regiao_do_filtro,
)


def test_as_27_unidades_da_federacao_estao_mapeadas():
    """26 estados e o Distrito Federal, nenhum a mais e nenhum a menos."""
    assert len(_REGIAO_DA_UF) == 27


@pytest.mark.parametrize(
    "regiao,quantidade",
    [(NORTE, 7), (NORDESTE, 9), (CENTRO_OESTE, 4), (SUDESTE, 4), (SUL, 3)],
)
def test_quantidade_de_ufs_por_regiao(regiao, quantidade):
    """Conferido contra a divisao oficial do IBGE."""
    assert sum(1 for r in _REGIAO_DA_UF.values() if r == regiao) == quantidade


@pytest.mark.parametrize(
    "uf,regiao",
    [
        ("SP", SUDESTE), ("RJ", SUDESTE), ("MG", SUDESTE), ("ES", SUDESTE),
        ("PR", SUL), ("SC", SUL), ("RS", SUL),
        ("DF", CENTRO_OESTE), ("GO", CENTRO_OESTE),
        ("BA", NORDESTE), ("PE", NORDESTE),
        ("AM", NORTE), ("TO", NORTE),
    ],
)
def test_ufs_conhecidas(uf, regiao):
    assert regiao_da_uf(uf) == regiao


@pytest.mark.parametrize("uf", ["sp", " sp ", "Sp"])
def test_caixa_e_espaco_nao_importam(uf):
    assert regiao_da_uf(uf) == SUDESTE


@pytest.mark.parametrize("uf", ["XX", "", None, "BR"])
def test_uf_desconhecida_ou_ausente_cai_no_fallback(uf):
    """Fallback visivel, e nao sumico: a loja aparece como cadastro a corrigir."""
    assert regiao_da_uf(uf) == SEM_REGIAO


# --------------------------------------------------------------------
# Filtro ?regiao= da API
# --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("sudeste", "Sudeste"),
        ("  CENTRO-OESTE ", "Centro-Oeste"),
        ("--", "--"),
        ("sp", "Sudeste"),
        ("DF", "Centro-Oeste"),
        ("Atlantida", "Atlantida"),
        ("", ""),
        (None, ""),
    ],
)
def test_regiao_do_filtro(entrada, esperado):
    assert regiao_do_filtro(entrada) == esperado
