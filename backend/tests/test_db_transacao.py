"""Transacao atomica: tudo ou nada.

A correcao concorrente do CA-03 depende desta garantia. Se ela falhasse
-- uma escrita aplicada e a outra nao --, uma correcao interrompida
deixaria a revisao gravada no historico sem atualizar o documento
corrente, e o lancamento passaria a mentir sobre a propria versao.
"""

import pytest
from google.api_core.exceptions import AlreadyExists

from app.db import em_transacao

pytestmark = pytest.mark.precisa_banco


def _ref(banco, nome):
    return banco.collection("teste").document(nome)


def test_escritas_sao_aplicadas_juntas(banco):
    def funcao(transacao):
        transacao.set(_ref(banco, "a"), {"v": 1})
        transacao.set(_ref(banco, "b"), {"v": 2})

    em_transacao(funcao)

    assert _ref(banco, "a").get().to_dict() == {"v": 1}
    assert _ref(banco, "b").get().to_dict() == {"v": 2}


def test_excecao_descarta_todas_as_escritas(banco):
    """A garantia que importa: falhou no meio, nada fica gravado."""

    def funcao(transacao):
        transacao.set(_ref(banco, "a"), {"v": 1})
        raise RuntimeError("falha depois da primeira escrita")

    with pytest.raises(RuntimeError):
        em_transacao(funcao)

    assert _ref(banco, "a").get().exists is False


def test_create_em_documento_existente_aborta_tudo(banco):
    """Um create que falha leva junto as outras escritas da transacao."""
    _ref(banco, "ocupado").set({"v": 0})

    def funcao(transacao):
        transacao.set(_ref(banco, "livre"), {"v": 1})
        transacao.create(_ref(banco, "ocupado"), {"v": 2})

    with pytest.raises(AlreadyExists):
        em_transacao(funcao)

    assert _ref(banco, "livre").get().exists is False
    assert _ref(banco, "ocupado").get().to_dict() == {"v": 0}


def test_devolve_o_resultado_da_funcao(banco):
    assert em_transacao(lambda transacao: 42) == 42


def test_leitura_dentro_da_transacao_ve_o_estado_atual(banco):
    _ref(banco, "contador").set({"n": 5})

    def incrementar(transacao):
        atual = _ref(banco, "contador").get(transaction=transacao).to_dict()["n"]
        transacao.set(_ref(banco, "contador"), {"n": atual + 1})
        return atual + 1

    assert em_transacao(incrementar) == 6
    assert _ref(banco, "contador").get().to_dict() == {"n": 6}
