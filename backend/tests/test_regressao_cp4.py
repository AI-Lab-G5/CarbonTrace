"""Cenario de regressao do CP4 -- #48, conferido de cabeca.

Fator de teste: eletricidade a 1,0 kg CO2e/kWh, para que kWh e kg sejam
o mesmo numero e qualquer pessoa confira o resultado sem calculadora.
Os valores nao representam fator de emissao real.

    loja-pr  PR (Sul)      200 kWh -> 200 kg
    loja-rj  RJ (Sudeste)  100 kWh -> 100 kg
    loja-sp  SP (Sudeste)  100 kWh -> 100 kg

    total            400
    Sudeste / Sul    200 / 200
    mediana          100   (100, 100, 200)
    loja-pr          +100% -> alerta (passa de 50%)
    empate rj/sp     desempata pelo codigo: rj antes de sp

O mesmo cenario e conferido em tres saidas -- dashboard (API), CSV e
PDF --, porque o defeito que este teste existe para pegar e uma delas
discordar das outras.
"""

import csv
import io
from decimal import Decimal

import pytest
from pypdf import PdfReader

from tests.conftest import publicar_versao_de_teste

pytestmark = pytest.mark.precisa_banco

MES = "2026-06"
LOJAS = (("loja-sp", "SP", "100"), ("loja-rj", "RJ", "100"), ("loja-pr", "PR", "200"))


@pytest.fixture
def snapshot(como_funcionario, banco):
    publicar_versao_de_teste(
        banco, "v-regressao", vigencia_inicio=MES, valores={"eletricidade": "1.0"}
    )
    for codigo, uf, quantidade in LOJAS:
        unidade = como_funcionario.post(
            "/v1/unidades",
            json={
                "codigo": codigo,
                "nome": f"Loja {uf}",
                "cidade": "Cidade",
                "uf": uf,
                "fontes_esperadas": ["eletricidade"],
            },
        ).json()["id"]
        resposta = como_funcionario.post(
            "/v1/consumos",
            json={
                "unidade_id": unidade,
                "competencia": MES,
                "fonte_id": "eletricidade",
                "quantidade": quantidade,
                "unidade_medida": "kWh",
            },
        )
        assert resposta.status_code == 201, resposta.text
    return como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()[
        "snapshot"
    ]


def test_dashboard(como_funcionario, snapshot):
    assert snapshot["total_kg_co2e"] == "400.000"
    assert snapshot["versoes_de_fator"] == ["v-regressao"]
    assert {r["regiao"]: r["emissao_kg_co2e"] for r in snapshot["por_regiao"]} == {
        "Sudeste": "200.000",
        "Sul": "200.000",
    }

    unidades = como_funcionario.get(f"/v1/snapshots/{snapshot['id']}/unidades").json()
    assert [(u["codigo"], u["posicao"]) for u in unidades["itens"]] == [
        ("loja-pr", 1),
        ("loja-rj", 2),
        ("loja-sp", 3),
    ]

    comp = como_funcionario.get(f"/v1/snapshots/{snapshot['id']}/comparacao").json()
    assert comp["disponivel"] is True
    assert comp["mediana_kg_co2e"] == "100.000"
    linhas = [(c["codigo"], c["desvio_percentual"], c["alerta"]) for c in comp["linhas"]]
    assert linhas == [
        ("loja-pr", "100.00", True),
        ("loja-rj", "0.00", False),
        ("loja-sp", "0.00", False),
    ]


def test_csv_diz_o_mesmo(como_funcionario, snapshot):
    texto = como_funcionario.get(f"/v1/snapshots/{snapshot['id']}/exportar.csv").text
    linhas = list(csv.DictReader(io.StringIO(texto)))

    assert linhas[0]["emissao_kg_co2e"] == "400.000"
    regioes = {
        linha["regiao"]: linha["emissao_kg_co2e"] for linha in linhas if linha["secao"] == "regiao"
    }
    assert regioes == {"Sudeste": "200.000", "Sul": "200.000"}
    assert [
        (linha["codigo_unidade"], linha["posicao"], linha["emissao_kg_co2e"])
        for linha in linhas
        if linha["secao"] == "unidade"
    ] == [("loja-pr", "1", "200.000"), ("loja-rj", "2", "100.000"), ("loja-sp", "3", "100.000")]
    assert sum(
        Decimal(linha["emissao_kg_co2e"]) for linha in linhas if linha["secao"] == "item"
    ) == Decimal("400")


def test_pdf_diz_o_mesmo(como_funcionario, snapshot):
    conteudo = como_funcionario.get(f"/v1/snapshots/{snapshot['id']}/exportar.pdf").content
    texto = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(conteudo)).pages)

    assert "Total da competencia: 400.000 kg CO2e" in texto
    assert "Mediana: 100.000 kg CO2e" in texto
    assert "Sudeste 2 200.000" in texto
    assert "Sul 1 200.000" in texto
    linha_pr = next(
        linha for linha in texto.splitlines() if linha.startswith("loja-pr") and "ALERTA" in linha
    )
    assert "100.00" in linha_pr
    assert texto.count("ALERTA") == 1
    # Sem fator preliminar neste cenario: o aviso nao aparece.
    assert "PRELIMINAR" not in texto
