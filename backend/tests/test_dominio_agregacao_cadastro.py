"""Agregacao que conhece o cadastro -- CA-04 da #48.

Ate o CP3 a agregacao so via lancamentos. Isso deixava tres buracos:
lancamento cancelado contava como valido, loja que nao lancou nada
sumia do dashboard, e loja com coleta pela metade entrava na mediana
puxando-a para baixo. Estes testes fecham cada um deles.
"""

from decimal import Decimal

from app.dominio.agregacao import (
    CadastroUnidade,
    Lancamento,
    TotalUnidade,
    agregar,
    comparar,
    elegiveis_para_mediana,
)

MES = "2026-01"


def _lanc(unidade_id, fonte, valor, *, status="ativo", regiao="Sudeste", codigo=None):
    return Lancamento(
        unidade_id=unidade_id,
        unidade_nome=unidade_id,
        regiao=regiao,
        fonte_id=fonte,
        escopo="2" if fonte == "eletricidade" else "1",
        emissao_kg_co2e=Decimal(valor),
        status=status,
        codigo=codigo,
    )


def _ficha(unidade_id, *, codigo=None, regiao="Sudeste", ativa=True, esperadas=("eletricidade",)):
    return CadastroUnidade(
        unidade_id=unidade_id,
        codigo=codigo or unidade_id,
        nome=f"Loja {unidade_id}",
        regiao=regiao,
        ativa=ativa,
        fontes_esperadas=tuple(esperadas),
    )


def _da(agregado, unidade_id) -> TotalUnidade:
    return next(u for u in agregado.por_unidade if u.unidade_id == unidade_id)


# --------------------------------------------------------------------
# Cancelados
# --------------------------------------------------------------------


def test_cancelado_nao_entra_em_total_nenhum():
    agregado = agregar(
        [
            _lanc("a", "eletricidade", "100.000"),
            _lanc("a", "diesel", "50.000", status="cancelado"),
        ],
        MES,
    )
    assert agregado.total_kg_co2e == Decimal("100.000")
    assert sum(r.emissao_kg_co2e for r in agregado.por_regiao) == Decimal("100.000")
    assert [e.escopo for e in agregado.por_escopo] == ["2"]


def test_cancelado_nao_conta_como_fonte_lancada_e_volta_a_ser_pendencia():
    agregado = agregar(
        [
            _lanc("a", "eletricidade", "100.000"),
            _lanc("a", "diesel", "50.000", status="cancelado"),
        ],
        MES,
        [_ficha("a", esperadas=("eletricidade", "diesel"))],
    )
    unidade = _da(agregado, "a")
    assert unidade.fontes_lancadas == 1
    assert unidade.pendencias == ("diesel",)
    assert unidade.parcial is True
    assert unidade.coleta_completa is False


def test_cancelado_com_numeros_fora_de_escala_nao_derruba_a_agregacao():
    """O cancelado nao conta; conferir a escala dele seria barrar um
    snapshot por causa de um numero que nao entra em lugar nenhum."""
    agregado = agregar(
        [_lanc("a", "eletricidade", "1.0001", status="cancelado")],
        MES,
    )
    assert agregado.total_kg_co2e == Decimal(0)


# --------------------------------------------------------------------
# Unidades sem lancamento
# --------------------------------------------------------------------


def test_unidade_ativa_sem_lancamento_aparece_com_zero_e_tudo_pendente():
    agregado = agregar(
        [_lanc("a", "eletricidade", "100.000")],
        MES,
        [_ficha("a"), _ficha("b", esperadas=("eletricidade", "diesel"))],
    )
    b = _da(agregado, "b")
    assert b.emissao_kg_co2e == Decimal(0)
    assert b.fontes_lancadas == 0
    assert b.pendencias == ("diesel", "eletricidade")
    assert b.parcial is False
    assert b.coleta_completa is False


def test_unidade_sem_lancamento_conta_na_regiao_sem_mudar_o_total():
    agregado = agregar(
        [_lanc("a", "eletricidade", "100.000", regiao="Sudeste")],
        MES,
        [_ficha("a", regiao="Sudeste"), _ficha("b", regiao="Sul")],
    )
    regioes = {r.regiao: r for r in agregado.por_regiao}
    assert regioes["Sul"].emissao_kg_co2e == Decimal(0)
    assert regioes["Sul"].unidades == 1
    assert agregado.total_kg_co2e == Decimal("100.000")


def test_unidade_so_com_cancelado_aparece_com_zero():
    agregado = agregar(
        [_lanc("b", "eletricidade", "80.000", status="cancelado")],
        MES,
        [_ficha("b")],
    )
    b = _da(agregado, "b")
    assert b.emissao_kg_co2e == Decimal(0)
    assert b.pendencias == ("eletricidade",)


def test_unidade_ativa_sem_fontes_esperadas_e_sem_lancamento_nao_aparece():
    """Sem fontes esperadas nao ha o que cobrar: listar a loja como zero
    sugeriria uma pendencia que o cadastro nao define."""
    agregado = agregar([], MES, [_ficha("b", esperadas=())])
    assert agregado.por_unidade == ()


def test_unidade_desativada_sem_lancamento_nao_aparece():
    agregado = agregar([], MES, [_ficha("b", ativa=False)])
    assert agregado.por_unidade == ()


def test_unidade_desativada_com_lancamento_valido_continua_no_total():
    agregado = agregar(
        [_lanc("a", "eletricidade", "100.000")],
        MES,
        [_ficha("a", ativa=False)],
    )
    a = _da(agregado, "a")
    assert agregado.total_kg_co2e == Decimal("100.000")
    assert a.unidade_ativa is False


# --------------------------------------------------------------------
# Cadastro como fonte da verdade
# --------------------------------------------------------------------


def test_regiao_e_nome_vem_do_cadastro():
    agregado = agregar(
        [_lanc("a", "eletricidade", "100.000", regiao="SP")],
        MES,
        [_ficha("a", regiao="Sudeste")],
    )
    a = _da(agregado, "a")
    assert a.regiao == "Sudeste"
    assert a.unidade_nome == "Loja a"
    assert [r.regiao for r in agregado.por_regiao] == ["Sudeste"]


def test_coleta_completa_quando_todas_as_esperadas_foram_lancadas():
    agregado = agregar(
        [_lanc("a", "eletricidade", "1.000"), _lanc("a", "diesel", "1.000")],
        MES,
        [_ficha("a", esperadas=("eletricidade", "diesel"))],
    )
    a = _da(agregado, "a")
    assert a.coleta_completa is True
    assert a.pendencias == ()
    assert a.parcial is False


def test_sem_cadastro_funciona_como_no_cp3():
    """Chamadas antigas (sem cadastro) continuam somando igual."""
    agregado = agregar([_lanc("a", "eletricidade", "100.000")], MES)
    a = _da(agregado, "a")
    assert a.emissao_kg_co2e == Decimal("100.000")
    assert a.coleta_completa is False


# --------------------------------------------------------------------
# Ordem e desempate por codigo
# --------------------------------------------------------------------


def test_empate_desempata_pelo_codigo_e_nao_pelo_id():
    """Ids sao aleatorios; o codigo e o que a pessoa le na tela."""
    agregado = agregar(
        [_lanc("zzz", "eletricidade", "100.000"), _lanc("aaa", "eletricidade", "100.000")],
        MES,
        [_ficha("zzz", codigo="loja-01"), _ficha("aaa", codigo="loja-02")],
    )
    assert [u.codigo for u in agregado.por_unidade] == ["loja-01", "loja-02"]


def test_comparacao_desempata_pelo_codigo():
    totais = [
        TotalUnidade("zzz", "z", "Sul", Decimal("100.000"), 1, True, codigo="loja-01"),
        TotalUnidade("aaa", "a", "Sul", Decimal("100.000"), 1, True, codigo="loja-02"),
        TotalUnidade("mmm", "m", "Sul", Decimal("100.000"), 1, True, codigo="loja-03"),
    ]
    comparacao = comparar(totais)
    assert [linha.unidade_id for linha in comparacao.linhas] == ["zzz", "aaa", "mmm"]


# --------------------------------------------------------------------
# Elegibilidade para a mediana
# --------------------------------------------------------------------


def test_so_ativa_com_coleta_completa_e_elegivel():
    agregado = agregar(
        [
            _lanc("completa", "eletricidade", "100.000"),
            _lanc("parcial", "eletricidade", "100.000"),
            _lanc("inativa", "eletricidade", "100.000"),
        ],
        MES,
        [
            _ficha("completa"),
            _ficha("parcial", esperadas=("eletricidade", "diesel")),
            _ficha("inativa", ativa=False),
            _ficha("zerada"),
        ],
    )
    assert [u.unidade_id for u in elegiveis_para_mediana(agregado.por_unidade)] == ["completa"]
