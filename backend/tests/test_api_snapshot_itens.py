"""Itens detalhados dentro do snapshot -- base da exportacao (J5 da #48).

O CSV e o PDF tem de sair do snapshot, e nao do dado vivo: um relatorio
de janeiro exportado em junho, depois de uma correcao, tem de mostrar o
que o snapshot de janeiro mostrou. Para isso o snapshot guarda cada
lancamento como estava -- quantidade, conversao, fator, versao, revisao,
status e autoria.
"""

import pytest

from app.db import colecao_do_tenant, colecao_global
from tests.conftest import TENANT_A, publicar_versao_de_teste

pytestmark = pytest.mark.precisa_banco

MES = "2026-01"


def _unidade(cliente, codigo, uf="SP"):
    resposta = cliente.post(
        "/v1/unidades",
        json={
            "codigo": codigo,
            "nome": f"Loja {codigo}",
            "cidade": "Sao Paulo",
            "uf": uf,
            "fontes_esperadas": ["eletricidade", "diesel"],
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def _lancar(cliente, unidade_id, fonte, quantidade, medida, competencia=MES):
    resposta = cliente.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_id,
            "competencia": competencia,
            "fonte_id": fonte,
            "quantidade": quantidade,
            "unidade_medida": medida,
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def _gerar(cliente, competencia=MES):
    resposta = cliente.post("/v1/snapshots", json={"competencia": competencia})
    assert resposta.status_code in (200, 201), resposta.text
    return resposta.json()["snapshot"]


def _itens(snapshot_id):
    docs = (
        colecao_do_tenant(TENANT_A, "snapshots")
        .document(snapshot_id)
        .collection("itens")
        .stream()
    )
    return {d.id: d.to_dict() for d in docs}


@pytest.fixture
def loja(como_funcionario):
    return _unidade(como_funcionario, "loja-01")


def test_cada_lancamento_vira_um_item_com_o_que_refaz_a_conta(como_funcionario, loja):
    consumo = _lancar(como_funcionario, loja, "eletricidade", "1.5", "MWh")
    snap = _gerar(como_funcionario)

    item = _itens(snap["id"])[consumo["id"]]
    assert item["codigo"] == "loja-01"
    assert item["regiao"] == "Sudeste"
    assert item["revisao"] == 1
    assert item["status"] == "ativo"
    assert item["quantidade_informada"] == "1.5"
    assert item["unidade_informada"] == "MWh"
    assert item["quantidade_convertida"] == "1500.0"
    assert item["unidade_base"] == "kWh"
    assert item["fator_versao"] == "v2"
    assert item["fator_valor"] == "0.0426"
    assert item["fator_status"] == "preliminar"
    assert item["fator_referencia"]
    assert item["emissao_kg_co2e"] == "63.900"
    assert item["criado_por_uid"] == "ana"


def test_item_cancelado_fica_marcado_e_nao_entra_no_total(como_funcionario, loja):
    eletricidade = _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    diesel = _lancar(como_funcionario, loja, "diesel", "10", "L")
    como_funcionario.post(
        f"/v1/consumos/{diesel['id']}/cancelar",
        json={"motivo": "duplicado", "revisao_base": 1},
    )
    snap = _gerar(como_funcionario)

    itens = _itens(snap["id"])
    assert itens[diesel["id"]]["status"] == "cancelado"
    assert itens[diesel["id"]]["revisao"] == 2
    assert itens[eletricidade["id"]]["status"] == "ativo"
    assert snap["total_kg_co2e"] == "63.900"


def test_item_guarda_a_revisao_vigente_na_geracao(como_funcionario, loja):
    consumo = _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    como_funcionario.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={
            "quantidade": "1000",
            "unidade_medida": "kWh",
            "motivo": "leitura errada",
            "revisao_base": 1,
        },
    )
    snap = _gerar(como_funcionario)

    item = _itens(snap["id"])[consumo["id"]]
    assert item["revisao"] == 2
    assert item["emissao_kg_co2e"] == "42.600"


def test_correcao_que_nao_muda_o_total_gera_versao_nova(como_funcionario, loja):
    """1500 kWh e 1,5 MWh dao a mesma emissao, mas o que a exportacao
    mostra mudou -- o reenvio nao pode devolver o snapshot antigo."""
    consumo = _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    primeira = _gerar(como_funcionario)

    como_funcionario.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={
            "quantidade": "1.5",
            "unidade_medida": "MWh",
            "motivo": "unidade da conta",
            "revisao_base": 1,
        },
    )
    segunda = _gerar(como_funcionario)

    assert segunda["total_kg_co2e"] == primeira["total_kg_co2e"]
    assert segunda["versao"] == primeira["versao"] + 1
    assert _itens(segunda["id"])[consumo["id"]]["unidade_informada"] == "MWh"
    # A anterior fica como estava.
    assert _itens(primeira["id"])[consumo["id"]]["unidade_informada"] == "kWh"


def test_reenvio_sem_mudanca_continua_sem_versao_nova(como_funcionario, loja):
    _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    primeira = _gerar(como_funcionario)
    resposta = como_funcionario.post("/v1/snapshots", json={"competencia": MES})
    assert resposta.status_code == 200
    assert resposta.json()["snapshot"]["id"] == primeira["id"]


def test_empresa_fica_congelada_no_snapshot(como_funcionario, loja):
    colecao_global("empresas").document(TENANT_A).set(
        {"codigo": TENANT_A, "nome": "Rede Exemplo S.A."}
    )
    _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    snap = _gerar(como_funcionario)
    assert snap["empresa_nome"] == "Rede Exemplo S.A."

    # Renomear a empresa depois nao reescreve o relatorio ja gerado.
    colecao_global("empresas").document(TENANT_A).set(
        {"codigo": TENANT_A, "nome": "Outro Nome"}
    )
    relido = como_funcionario.get(f"/v1/snapshots/{snap['id']}").json()
    assert relido["empresa_nome"] == "Rede Exemplo S.A."


def test_fator_preliminar_e_sinalizado(como_funcionario, loja):
    _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh")
    snap = _gerar(como_funcionario)
    assert snap["versoes_de_fator"] == ["v2"]
    assert snap["tem_fator_preliminar"] is True


def test_sem_fator_preliminar_sem_aviso(como_funcionario, banco, loja):
    publicar_versao_de_teste(banco, "v-teste", vigencia_inicio="2026-06")
    _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh", competencia="2026-06")
    snap = _gerar(como_funcionario, "2026-06")
    assert snap["versoes_de_fator"] == ["v-teste"]
    assert snap["tem_fator_preliminar"] is False


def test_cancelado_com_fator_preliminar_nao_acende_o_aviso(como_funcionario, banco, loja):
    """O aviso diz respeito ao numero publicado; um cancelado nao entra nele."""
    diesel = _lancar(como_funcionario, loja, "diesel", "10", "L", competencia="2026-06")
    publicar_versao_de_teste(banco, "v-teste", vigencia_inicio="2026-06")
    _lancar(como_funcionario, loja, "eletricidade", "1500", "kWh", competencia="2026-06")
    como_funcionario.post(
        f"/v1/consumos/{diesel['id']}/cancelar",
        json={"motivo": "duplicado", "revisao_base": 1},
    )
    snap = _gerar(como_funcionario, "2026-06")
    assert snap["versoes_de_fator"] == ["v-teste"]
    assert snap["tem_fator_preliminar"] is False
