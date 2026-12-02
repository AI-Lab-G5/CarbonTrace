"""Pendencias, coleta parcial e completa -- CA-04 da #48."""

from app.dominio.coleta import situacao_da_coleta


def test_tudo_lancado_e_coleta_completa():
    s = situacao_da_coleta(["eletricidade", "diesel"], ["diesel", "eletricidade"])
    assert s.pendencias == ()
    assert s.coleta_completa is True
    assert s.parcial is False


def test_faltando_uma_fonte_e_parcial():
    s = situacao_da_coleta(["eletricidade", "diesel", "glp"], ["eletricidade"])
    assert s.pendencias == ("diesel", "glp")
    assert s.parcial is True
    assert s.coleta_completa is False


def test_nada_lancado_e_pendente_mas_nao_parcial():
    """Parcial e "comecou e nao terminou". Quem nao comecou e so pendente."""
    s = situacao_da_coleta(["eletricidade", "diesel"], [])
    assert s.pendencias == ("diesel", "eletricidade")
    assert s.parcial is False
    assert s.coleta_completa is False


def test_sem_fontes_esperadas_nada_se_afirma():
    """Expectativa desconhecida: nem completa, nem parcial, nem pendente."""
    s = situacao_da_coleta([], ["eletricidade"])
    assert s.pendencias == ()
    assert s.parcial is False
    assert s.coleta_completa is False


def test_fonte_fora_das_esperadas_nao_atrapalha():
    s = situacao_da_coleta(["eletricidade"], ["eletricidade", "diesel"])
    assert s.coleta_completa is True
    assert s.pendencias == ()


def test_so_fonte_fora_das_esperadas_nao_conta_como_comecado():
    s = situacao_da_coleta(["eletricidade"], ["diesel"])
    assert s.pendencias == ("eletricidade",)
    assert s.parcial is False


def test_pendencias_vem_em_ordem_alfabetica():
    """Ordem estavel: o PDF exportado hoje e daqui a um ano lista igual."""
    s = situacao_da_coleta(["glp", "diesel", "eletricidade", "gasolina"], [])
    assert s.pendencias == ("diesel", "eletricidade", "gasolina", "glp")
