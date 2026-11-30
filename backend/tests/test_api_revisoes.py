"""Revisoes de lancamento: criacao, correcao, cancelamento -- CA-03 da #48."""

import pytest

pytestmark = pytest.mark.precisa_banco

UNIDADE = {"codigo": "asa-norte", "nome": "Loja Asa Norte", "cidade": "Brasilia", "uf": "DF"}


def _lancamento(unidade_id, quantidade="1500", competencia="2026-01", fonte="eletricidade"):
    unidade_medida = {"eletricidade": "kWh", "diesel": "L", "glp": "kg"}[fonte]
    return {
        "unidade_id": unidade_id,
        "competencia": competencia,
        "fonte_id": fonte,
        "quantidade": quantidade,
        "unidade_medida": unidade_medida,
    }


@pytest.fixture
def unidade(como_funcionario):
    return como_funcionario.post("/v1/unidades", json=UNIDADE).json()["id"]


def _revisoes_gravadas(banco, consumo_id):
    return [
        d.to_dict()
        for d in banco.collection("tenants")
        .document("empresa-a")
        .collection("consumos")
        .document(consumo_id)
        .collection("revisoes")
        .stream()
    ]


# --------------------------------------------------------------------
# Criacao
# --------------------------------------------------------------------


def test_criar_devolve_201_com_revisao_1_ativa(como_funcionario, unidade):
    resposta = como_funcionario.post("/v1/consumos", json=_lancamento(unidade))
    assert resposta.status_code == 201

    corpo = resposta.json()
    assert corpo["revisao_atual"] == 1
    assert corpo["status"] == "ativo"
    assert corpo["emissao_kg_co2e"] == "63.900"


def test_criar_grava_a_revisao_1_no_historico(como_funcionario, unidade, banco):
    criado = como_funcionario.post("/v1/consumos", json=_lancamento(unidade)).json()

    revisoes = _revisoes_gravadas(banco, criado["id"])
    assert len(revisoes) == 1
    assert revisoes[0]["revisao"] == 1
    assert revisoes[0]["tipo"] == "criacao"
    assert revisoes[0]["emissao_kg_co2e"] == "63.900"
    assert revisoes[0]["registrado_por_uid"] == "ana"


def test_duplicado_da_409_e_nao_sobrescreve(como_funcionario, unidade):
    """A regra central do CA-03: o segundo POST nao apaga o primeiro."""
    como_funcionario.post("/v1/consumos", json=_lancamento(unidade, "1500"))

    repetido = como_funcionario.post("/v1/consumos", json=_lancamento(unidade, "9999"))
    assert repetido.status_code == 409
    assert "/corrigir" in repetido.json()["detail"]

    lista = como_funcionario.get(f"/v1/consumos?unidade_id={unidade}").json()
    assert lista["total_na_pagina"] == 1
    assert lista["itens"][0]["emissao_kg_co2e"] == "63.900"


def test_mesma_unidade_outra_fonte_nao_conflita(como_funcionario, unidade):
    como_funcionario.post("/v1/consumos", json=_lancamento(unidade))
    outra = como_funcionario.post(
        "/v1/consumos", json=_lancamento(unidade, "100", fonte="diesel")
    )
    assert outra.status_code == 201


def test_mesma_unidade_outro_mes_nao_conflita(como_funcionario, unidade):
    como_funcionario.post("/v1/consumos", json=_lancamento(unidade))
    outro = como_funcionario.post(
        "/v1/consumos", json=_lancamento(unidade, competencia="2026-02")
    )
    assert outro.status_code == 201


def test_criacao_respeita_idempotency_key(como_funcionario, unidade, banco):
    """Reenvio de rede devolve a criacao, em vez de 409 a quem nao errou."""
    cabecalhos = {"Idempotency-Key": "criar-1"}
    primeiro = como_funcionario.post(
        "/v1/consumos", json=_lancamento(unidade), headers=cabecalhos
    )
    segundo = como_funcionario.post(
        "/v1/consumos", json=_lancamento(unidade), headers=cabecalhos
    )

    assert primeiro.status_code == segundo.status_code == 201
    assert segundo.json() == primeiro.json()
    assert len(_revisoes_gravadas(banco, primeiro.json()["id"])) == 1


def test_criacao_em_unidade_inexistente_da_404(como_funcionario):
    assert (
        como_funcionario.post("/v1/consumos", json=_lancamento("nao-existe")).status_code
        == 404
    )


# --------------------------------------------------------------------
# Historico
# --------------------------------------------------------------------


def test_historico_de_lancamento_novo_tem_so_a_revisao_1(como_funcionario, unidade):
    criado = como_funcionario.post("/v1/consumos", json=_lancamento(unidade)).json()

    historico = como_funcionario.get(f"/v1/consumos/{criado['id']}/revisoes").json()
    assert historico["total_na_pagina"] == 1
    revisao = historico["itens"][0]
    assert revisao["revisao"] == 1
    assert revisao["tipo"] == "criacao"
    assert revisao["motivo"] is None
    assert revisao["fator_versao"] == "v2"
    assert revisao["emissao_kg_co2e"] == "63.900"


def test_historico_de_outra_empresa_da_404(como_funcionario, como_outra_empresa, unidade):
    criado = como_funcionario.post("/v1/consumos", json=_lancamento(unidade)).json()
    assert (
        como_outra_empresa.get(f"/v1/consumos/{criado['id']}/revisoes").status_code
        == 404
    )


def test_historico_de_lancamento_inexistente_da_404(como_funcionario):
    assert como_funcionario.get("/v1/consumos/nao-existe/revisoes").status_code == 404
