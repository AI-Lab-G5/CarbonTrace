"""Regras de alteracao de um lancamento -- CA-03 da #48."""

import pytest

from app.dominio.revisoes import (
    ATIVO,
    CANCELADO,
    LancamentoCancelado,
    MotivoObrigatorio,
    RevisaoDesatualizada,
    conferir_alteracao,
)


def _conferir(**mudancas):
    base = {
        "status_atual": ATIVO,
        "revisao_atual": 1,
        "revisao_base": 1,
        "motivo": "leitura errada do medidor",
    }
    return conferir_alteracao(**{**base, **mudancas})


def test_alteracao_valida_devolve_a_proxima_revisao():
    assert _conferir() == 2


def test_numeracao_segue_a_revisao_atual():
    assert _conferir(revisao_atual=7, revisao_base=7) == 8


def test_base_desatualizada_e_recusada():
    """O caso que o controle otimista existe para pegar.

    Duas pessoas abriram a revisao 1. A primeira corrigiu e criou a 2.
    A segunda envia a correcao dela ainda sobre a 1 -- se fosse aceita,
    apagaria a da primeira sem ninguem saber.
    """
    with pytest.raises(RevisaoDesatualizada) as erro:
        _conferir(revisao_atual=2, revisao_base=1)
    assert erro.value.revisao_atual == 2
    assert erro.value.revisao_base == 1
    assert "Recarregue" in erro.value.mensagem()


def test_base_a_frente_da_atual_tambem_e_recusada():
    """Base maior que a atual nao existe -- e defeito de cliente."""
    with pytest.raises(RevisaoDesatualizada):
        _conferir(revisao_atual=1, revisao_base=5)


def test_cancelado_nao_aceita_alteracao():
    with pytest.raises(LancamentoCancelado):
        _conferir(status_atual=CANCELADO)


def test_cancelado_tem_precedencia_sobre_revisao_desatualizada():
    """Mensagem certa: dizer 'recarregue' a quem nunca vai conseguir alterar seria inutil."""
    with pytest.raises(LancamentoCancelado):
        _conferir(status_atual=CANCELADO, revisao_atual=3, revisao_base=1)


@pytest.mark.parametrize("motivo", ["", "   ", None])
def test_motivo_vazio_e_recusado(motivo):
    with pytest.raises(MotivoObrigatorio):
        _conferir(motivo=motivo)


def test_motivo_tem_precedencia_sobre_tudo():
    with pytest.raises(MotivoObrigatorio):
        _conferir(motivo="", status_atual=CANCELADO, revisao_base=9)
