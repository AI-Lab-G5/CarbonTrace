"""Exportacao CSV de um snapshot -- J5 da #48 (CA-05)."""

import csv
import io
from decimal import Decimal

import pytest

from app.services.exportacao import COLUNAS_CSV

pytestmark = pytest.mark.precisa_banco

MES = "2026-01"


def _unidade(cliente, codigo, uf, esperadas=("eletricidade",)):
    resposta = cliente.post(
        "/v1/unidades",
        json={
            "codigo": codigo,
            "nome": f"Loja {codigo}",
            "cidade": "Cidade",
            "uf": uf,
            "fontes_esperadas": list(esperadas),
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def _lancar(cliente, unidade_id, quantidade, fonte="eletricidade", medida="kWh"):
    resposta = cliente.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_id,
            "competencia": MES,
            "fonte_id": fonte,
            "quantidade": quantidade,
            "unidade_medida": medida,
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


@pytest.fixture
def snapshot(como_funcionario):
    a = _unidade(como_funcionario, "loja-a", "SP")
    b = _unidade(como_funcionario, "loja-b", "PR")
    _unidade(como_funcionario, "loja-c", "RJ")  # nao lancou: pendente
    _lancar(como_funcionario, a, "1500")
    _lancar(como_funcionario, b, "1000")
    return como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()[
        "snapshot"
    ]


def _exportar(cliente, snapshot_id):
    return cliente.get(f"/v1/snapshots/{snapshot_id}/exportar.csv")


def _ler(texto):
    return list(csv.DictReader(io.StringIO(texto)))


def test_responde_csv_como_anexo(como_funcionario, snapshot):
    resposta = _exportar(como_funcionario, snapshot["id"])
    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/csv")
    assert (
        resposta.headers["content-disposition"]
        == 'attachment; filename="carbontrace_2026-01_v001.csv"'
    )


def test_cabecalho_fixo(como_funcionario, snapshot):
    texto = _exportar(como_funcionario, snapshot["id"]).text
    assert texto.split("\r\n")[0] == ",".join(COLUNAS_CSV)


def test_secoes_na_ordem(como_funcionario, snapshot):
    linhas = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    secoes = [linha["secao"] for linha in linhas]
    # SP e RJ sao Sudeste, PR e Sul: duas regioes. Tres unidades (uma
    # pendente) e dois itens.
    assert secoes == (
        ["snapshot", "regiao", "regiao", "escopo"] + ["unidade"] * 3 + ["item"] * 2
    )


def test_total_do_csv_bate_com_o_snapshot(como_funcionario, snapshot):
    linhas = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    por_secao = {}
    for linha in linhas:
        por_secao.setdefault(linha["secao"], []).append(linha)

    total = Decimal(por_secao["snapshot"][0]["emissao_kg_co2e"])
    assert total == Decimal(snapshot["total_kg_co2e"]) == Decimal("106.500")
    for secao in ("regiao", "escopo", "unidade", "item"):
        soma = sum(Decimal(linha["emissao_kg_co2e"]) for linha in por_secao[secao])
        assert soma == total, secao


def test_numeros_saem_como_gravados(como_funcionario, snapshot):
    linhas = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    item = next(
        linha
        for linha in linhas
        if linha["codigo_unidade"] == "loja-a" and linha["secao"] == "item"
    )
    assert item["emissao_kg_co2e"] == "63.900"
    assert item["fator_valor"] == "0.0426"
    assert item["fator_versao"] == "v2"
    assert item["fator_status"] == "preliminar"
    assert item["revisao"] == "1"
    assert item["status"] == "ativo"


def test_pendencia_aparece_na_linha_da_unidade(como_funcionario, snapshot):
    linhas = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    c = next(
        linha
        for linha in linhas
        if linha["secao"] == "unidade" and linha["codigo_unidade"] == "loja-c"
    )
    assert c["emissao_kg_co2e"] == "0.000"
    assert c["pendencias"] == "eletricidade"
    assert c["coleta_completa"] == "nao"
    assert c["regiao"] == "Sudeste"


def test_cabecalho_do_snapshot_traz_auditoria(como_funcionario, snapshot):
    linha = _ler(_exportar(como_funcionario, snapshot["id"]).text)[0]
    assert linha["impressao_digital"] == snapshot["impressao_digital"]
    assert linha["gerado_por_uid"] == "ana"
    assert linha["tem_fator_preliminar"] == "sim"
    assert linha["fator_versao"] == "v2"
    assert linha["exportado_em"]


def test_reexportar_muda_so_exportado_em(como_funcionario, snapshot):
    primeira = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    segunda = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    for linha in primeira + segunda:
        linha.pop("exportado_em")
    assert primeira == segunda


def test_exporta_o_snapshot_e_nao_o_dado_vivo(como_funcionario, snapshot):
    """Corrigir depois de gerar nao muda o CSV do snapshot ja gerado."""
    consumo_id = next(
        linha["consumo_id"]
        for linha in _ler(_exportar(como_funcionario, snapshot["id"]).text)
        if linha["secao"] == "item" and linha["codigo_unidade"] == "loja-a"
    )
    corrigido = como_funcionario.post(
        f"/v1/consumos/{consumo_id}/corrigir",
        json={
            "quantidade": "3000",
            "unidade_medida": "kWh",
            "motivo": "leitura errada",
            "revisao_base": 1,
        },
    )
    assert corrigido.status_code == 200

    linhas = _ler(_exportar(como_funcionario, snapshot["id"]).text)
    assert linhas[0]["emissao_kg_co2e"] == "106.500"
    item = next(linha for linha in linhas if linha["consumo_id"] == consumo_id)
    assert item["revisao"] == "1"


def test_lancamento_cancelado_sai_marcado(como_funcionario):
    a = _unidade(como_funcionario, "loja-a", "SP", esperadas=("eletricidade", "diesel"))
    _lancar(como_funcionario, a, "1500")
    diesel = _lancar(como_funcionario, a, "10", fonte="diesel", medida="L")
    como_funcionario.post(
        f"/v1/consumos/{diesel['id']}/cancelar",
        json={"motivo": "duplicado", "revisao_base": 1},
    )
    snap = como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()["snapshot"]

    linhas = _ler(_exportar(como_funcionario, snap["id"]).text)
    cancelado = next(linha for linha in linhas if linha["consumo_id"] == diesel["id"])
    assert cancelado["status"] == "cancelado"
    # O total do CSV e o dos que contam, nao a soma de todos os itens.
    assert linhas[0]["emissao_kg_co2e"] == "63.900"


def test_competencia_sem_lancamento_exporta_so_o_cabecalho_do_snapshot(como_funcionario):
    snap = como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()["snapshot"]
    linhas = _ler(_exportar(como_funcionario, snap["id"]).text)
    assert [linha["secao"] for linha in linhas] == ["snapshot"]
    assert linhas[0]["emissao_kg_co2e"] == "0.000"


def test_nomes_com_acento_e_virgula_sobrevivem(como_funcionario):
    resposta = como_funcionario.post(
        "/v1/unidades",
        json={
            "codigo": "sao-joao",
            "nome": 'Loja São João, "Centro"',
            "cidade": "Cidade",
            "uf": "MG",
            "fontes_esperadas": ["eletricidade"],
        },
    )
    _lancar(como_funcionario, resposta.json()["id"], "1500")
    snap = como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()["snapshot"]

    linhas = _ler(_exportar(como_funcionario, snap["id"]).text)
    unidade = next(linha for linha in linhas if linha["secao"] == "unidade")
    assert unidade["unidade_nome"] == 'Loja São João, "Centro"'


def test_snapshot_inexistente_e_404(como_funcionario):
    assert _exportar(como_funcionario, "2026-01_v999").status_code == 404


def test_outra_empresa_nao_exporta(como_funcionario, como_outra_empresa, snapshot):
    assert _exportar(como_outra_empresa, snapshot["id"]).status_code == 404


def test_unidades_saem_na_ordem_do_ranking_e_nao_do_id():
    """Ids escolhidos para que a ordem alfabetica seja a inversa do
    ranking: so a ordenacao por `posicao` passa."""
    from app.db import colecao_do_tenant
    from app.services.exportacao import carregar
    from tests.conftest import TENANT_A

    ref = colecao_do_tenant(TENANT_A, "snapshots").document("2026-01_v001")
    ref.set({"competencia": "2026-01", "versao": 1})
    for doc_id, posicao in (("aaa", 3), ("mmm", 2), ("zzz", 1)):
        ref.collection("unidades").document(doc_id).set(
            {"unidade_id": doc_id, "posicao": posicao}
        )

    relatorio = carregar(TENANT_A, "2026-01_v001")
    assert [u["unidade_id"] for u in relatorio.unidades] == ["zzz", "mmm", "aaa"]


def test_itens_saem_por_codigo_da_unidade_e_fonte():
    from app.db import colecao_do_tenant
    from app.services.exportacao import carregar
    from tests.conftest import TENANT_A

    ref = colecao_do_tenant(TENANT_A, "snapshots").document("2026-01_v001")
    ref.set({"competencia": "2026-01", "versao": 1})
    for unidade, codigo, fonte in (
        ("aaa", "loja-02", "eletricidade"),
        ("zzz", "loja-01", "eletricidade"),
        ("zzz", "loja-01", "diesel"),
    ):
        consumo_id = f"{unidade}_2026-01_{fonte}"
        ref.collection("itens").document(consumo_id).set(
            {
                "consumo_id": consumo_id,
                "unidade_id": unidade,
                "codigo": codigo,
                "fonte_id": fonte,
            }
        )

    relatorio = carregar(TENANT_A, "2026-01_v001")
    assert [(i["codigo"], i["fonte_id"]) for i in relatorio.itens] == [
        ("loja-01", "diesel"),
        ("loja-01", "eletricidade"),
        ("loja-02", "eletricidade"),
    ]


def test_item_traz_quem_lancou_e_quem_alterou(como_funcionario, como_colega):
    """CA-05: UID e datas. Ana lanca, Carlos corrige."""
    unidade = _unidade(como_funcionario, "loja-a", "SP")
    consumo = _lancar(como_funcionario, unidade, "1500")
    como_colega.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={
            "quantidade": "1000",
            "unidade_medida": "kWh",
            "motivo": "leitura errada",
            "revisao_base": 1,
        },
    )
    snap = como_funcionario.post("/v1/snapshots", json={"competencia": MES}).json()["snapshot"]

    item = next(
        linha
        for linha in _ler(_exportar(como_funcionario, snap["id"]).text)
        if linha["secao"] == "item"
    )
    assert item["lancado_por_uid"] == "ana"
    assert item["lancado_em"]
    assert item["alterado_por_uid"] == "carlos"
    assert item["alterado_em"] >= item["lancado_em"]
