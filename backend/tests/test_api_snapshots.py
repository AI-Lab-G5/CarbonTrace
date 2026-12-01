"""Snapshots e agregados pela API -- Jornada 4 (issue #35).

Cobre o que o dominio sozinho nao pode provar: que a leitura nao grava,
que reenviar nao duplica, que versoes anteriores ficam, que a paginacao
respeita 20/100 e que empresa nenhuma ve o snapshot da outra.
"""

import pytest

pytestmark = pytest.mark.precisa_banco

# 1500 kWh x 0,0426 (v2, vigente em 2026) = 63,900, conferido a mao.
EMISSAO_1500_KWH = "63.900"


def _criar_unidade(cliente, nome, uf="DF", fontes_esperadas=("eletricidade",)):
    resposta = cliente.post(
        "/v1/unidades",
        json={
            "codigo": nome.lower().replace(" ", "-"),
            "nome": nome,
            "cidade": "Brasilia",
            "uf": uf,
            "fontes_esperadas": list(fontes_esperadas),
        },
    )
    assert resposta.status_code == 201
    return resposta.json()["id"]


def _lancar(cliente, unidade_id, competencia, quantidade, fonte="eletricidade"):
    unidade_medida = {"eletricidade": "kWh", "diesel": "L", "glp": "kg"}[fonte]
    resposta = cliente.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_id,
            "competencia": competencia,
            "fonte_id": fonte,
            "quantidade": quantidade,
            "unidade_medida": unidade_medida,
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def _corrigir(cliente, unidade_id, competencia, quantidade, fonte="eletricidade"):
    """Muda um lancamento existente pela correcao, com a revisao atual como base.

    Antes do CP4 estes testes mudavam o dado lancando de novo, porque o
    PUT sobrescrevia. Agora um lancamento repetido da 409, e a unica
    forma de mudar o valor e corrigir -- o que tambem e o que estes
    testes querem exercitar: o dado de origem mudou, o snapshot nao.
    """
    unidade_medida = {"eletricidade": "kWh", "diesel": "L", "glp": "kg"}[fonte]
    consumo_id = f"{unidade_id}_{competencia}_{fonte}"
    atual = cliente.get(f"/v1/consumos/{consumo_id}").json()
    resposta = cliente.post(
        f"/v1/consumos/{consumo_id}/corrigir",
        json={
            "quantidade": quantidade,
            "unidade_medida": unidade_medida,
            "motivo": "valor revisado",
            "revisao_base": atual["revisao_atual"],
        },
    )
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


@pytest.fixture
def rede(como_funcionario):
    """Tres unidades em duas regioes, com lancamentos em dois meses.

    E o cenario minimo que o CA-04 pede, montado pela API de verdade.
    """
    unidades = {
        "a": _criar_unidade(como_funcionario, "Loja Asa Norte", "DF"),
        "b": _criar_unidade(como_funcionario, "Loja Taguatinga", "DF"),
        "c": _criar_unidade(como_funcionario, "Centro de Distribuicao", "SP"),
    }
    for apelido, quantidade in (("a", "1500"), ("b", "1000"), ("c", "3000")):
        _lancar(como_funcionario, unidades[apelido], "2026-01", quantidade)
    _lancar(como_funcionario, unidades["a"], "2026-02", "2000")
    return unidades


# --------------------------------------------------------------------
# Geracao
# --------------------------------------------------------------------


def test_gerar_cria_a_primeira_versao(como_funcionario, rede):
    resposta = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    )
    assert resposta.status_code == 201

    corpo = resposta.json()
    assert corpo["criado"] is True
    assert corpo["snapshot"]["id"] == "2026-01_v001"
    assert corpo["snapshot"]["versao"] == 1
    assert corpo["snapshot"]["unidades_no_total"] == 3


def test_geracao_registra_autoria_e_data_utc(como_funcionario, rede):
    from datetime import datetime

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert snap["gerado_por_uid"] == "ana"
    instante = datetime.fromisoformat(snap["gerado_em"])
    assert instante.tzinfo is not None
    assert instante.utcoffset().total_seconds() == 0


def test_total_conferido_a_mao(como_funcionario, rede):
    """1500 + 1000 + 3000 kWh x 0,0426 = 63,900 + 42,600 + 127,800."""
    corpo = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()
    assert corpo["snapshot"]["total_kg_co2e"] == "234.300"


def test_numeros_saem_como_texto(como_funcionario, rede):
    """CA-02 tambem no agregado: nenhum total sai como decimal JSON."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert isinstance(snap["total_kg_co2e"], str)
    assert all(isinstance(r["emissao_kg_co2e"], str) for r in snap["por_regiao"])
    assert all(isinstance(e["emissao_kg_co2e"], str) for e in snap["por_escopo"])


def test_regiao_e_a_macrorregiao_do_ibge(como_funcionario, rede):
    """DF e Centro-Oeste (63,900 + 42,600); SP e Sudeste (127,800)."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    por_regiao = {r["regiao"]: r for r in snap["por_regiao"]}
    assert set(por_regiao) == {"Centro-Oeste", "Sudeste"}
    assert por_regiao["Centro-Oeste"]["emissao_kg_co2e"] == "106.500"
    assert por_regiao["Centro-Oeste"]["unidades"] == 2
    assert por_regiao["Sudeste"]["emissao_kg_co2e"] == "127.800"
    assert por_regiao["Sudeste"]["unidades"] == 1


def test_uf_desconhecida_cai_em_sem_regiao_e_nao_some(como_funcionario):
    unidade = _criar_unidade(como_funcionario, "Loja Exterior", "XX")
    _lancar(como_funcionario, unidade, "2026-01", "1500")
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert [r["regiao"] for r in snap["por_regiao"]] == ["--"]
    assert snap["total_kg_co2e"] == EMISSAO_1500_KWH


def test_recortes_batem_com_o_total_pela_api(como_funcionario, rede):
    """CA-04 ponta a ponta: a igualdade sobrevive ao ir e voltar do banco.

    E o que o teste de dominio nao alcanca -- se a serializacao perdesse
    uma casa em algum lugar, apareceria aqui.
    """
    from decimal import Decimal

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    total = Decimal(snap["total_kg_co2e"])
    por_regiao = sum(Decimal(r["emissao_kg_co2e"]) for r in snap["por_regiao"])
    por_escopo = sum(Decimal(e["emissao_kg_co2e"]) for e in snap["por_escopo"])

    unidades = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?limite=100"
    ).json()
    por_unidade = sum(Decimal(u["emissao_kg_co2e"]) for u in unidades["itens"])

    assert total == por_regiao == por_escopo == por_unidade


def test_meses_sao_independentes(como_funcionario, rede):
    janeiro = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    fevereiro = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-02"}
    ).json()["snapshot"]

    assert janeiro["total_kg_co2e"] == "234.300"
    assert fevereiro["total_kg_co2e"] == "85.200"
    # As outras duas lojas nao lancaram em fevereiro e aparecem com zero
    # e pendencia -- o total nao muda, mas ninguem some do dashboard.
    assert fevereiro["unidades_no_total"] == 3


def test_competencia_invalida_e_recusada(como_funcionario):
    assert (
        como_funcionario.post(
            "/v1/snapshots", json={"competencia": "2026-13"}
        ).status_code
        == 422
    )


# --------------------------------------------------------------------
# CA-03: reenvio nao duplica, versao anterior fica
# --------------------------------------------------------------------


def test_reenviar_sem_mudanca_nao_cria_versao_nova(como_funcionario, rede):
    """A regra de reenvio do CA-03, dita em numeros."""
    primeiro = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    segundo = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    assert primeiro.status_code == 201
    assert segundo.status_code == 200
    assert segundo.json()["criado"] is False
    assert segundo.json()["snapshot"]["id"] == primeiro.json()["snapshot"]["id"]

    lista = como_funcionario.get("/v1/snapshots?competencia=2026-01").json()
    assert lista["total_na_pagina"] == 1


def test_mudanca_no_lancamento_cria_versao_nova(como_funcionario, rede):
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    _corrigir(como_funcionario, rede["a"], "2026-01", "5000")

    segundo = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    assert segundo.status_code == 201
    assert segundo.json()["snapshot"]["id"] == "2026-01_v002"
    assert segundo.json()["snapshot"]["versao"] == 2


def test_versao_anterior_e_preservada(como_funcionario, rede):
    """CA-04: snapshots anteriores continuam la, com o numero da epoca.

    E o que separa snapshot de cache: o historico publicado nao muda
    quando o dado de origem muda.
    """
    primeiro = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    _corrigir(como_funcionario, rede["a"], "2026-01", "5000")
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    antigo = como_funcionario.get(f"/v1/snapshots/{primeiro['id']}")
    assert antigo.status_code == 200
    assert antigo.json()["total_kg_co2e"] == "234.300"

    lista = como_funcionario.get("/v1/snapshots?competencia=2026-01").json()
    assert {s["id"] for s in lista["itens"]} == {"2026-01_v001", "2026-01_v002"}


def test_impressao_digital_muda_com_o_conteudo(como_funcionario, rede):
    primeiro = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    _corrigir(como_funcionario, rede["a"], "2026-01", "5000")
    segundo = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert primeiro["impressao_digital"] != segundo["impressao_digital"]


def test_leitura_nunca_gera_snapshot(como_funcionario, rede):
    """CA-03 em letra: consulta nao dispara escrita.

    Varias leituras depois da geracao, e a contagem de snapshots nao se
    mexe. Um GET que gerasse sob demanda passaria em todo teste de
    conteudo e falharia aqui.
    """
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    for _ in range(3):
        como_funcionario.get(f"/v1/snapshots/{snap['id']}")
        como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades")
        como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao")
        como_funcionario.get("/v1/agregados?competencia=2026-01")
        como_funcionario.get("/v1/snapshots")

    lista = como_funcionario.get("/v1/snapshots?competencia=2026-01").json()
    assert lista["total_na_pagina"] == 1


def test_competencia_sem_snapshot_nao_gera_na_leitura(como_funcionario, rede):
    """404 e a resposta certa: gerar seria escrita escondida num GET."""
    resposta = como_funcionario.get("/v1/agregados?competencia=2026-03")
    assert resposta.status_code == 404
    assert "POST /v1/snapshots" in resposta.json()["detail"]


def test_agregado_vigente_e_a_maior_versao(como_funcionario, rede):
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    _corrigir(como_funcionario, rede["a"], "2026-01", "5000")
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    vigente = como_funcionario.get("/v1/agregados?competencia=2026-01").json()
    assert vigente["id"] == "2026-01_v002"
    assert vigente["versao"] == 2


# --------------------------------------------------------------------
# CA-07: paginacao 20/100 e filtros
# --------------------------------------------------------------------


def test_limite_padrao_e_vinte(como_funcionario, rede):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    pagina = como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades").json()
    assert pagina["limite"] == 20


def test_limite_acima_de_cem_e_recusado(como_funcionario, rede):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    resposta = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?limite=101"
    )
    assert resposta.status_code == 422


def test_total_nao_depende_da_pagina(como_funcionario, rede):
    """CA-07: o total vem do snapshot, nao da soma da pagina aberta."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    pagina = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?limite=1"
    ).json()
    assert pagina["total_na_pagina"] == 1
    assert pagina["proximo_cursor"] is not None

    cabecalho = como_funcionario.get(f"/v1/snapshots/{snap['id']}").json()
    assert cabecalho["total_kg_co2e"] == "234.300"
    assert cabecalho["unidades_no_total"] == 3


def test_percorrer_as_paginas_cobre_a_rede(como_funcionario, rede):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    vistos, cursor, voltas = [], None, 0
    while True:
        url = f"/v1/snapshots/{snap['id']}/unidades?limite=2"
        if cursor:
            url += f"&cursor={cursor}"
        pagina = como_funcionario.get(url).json()
        vistos.extend(u["unidade_id"] for u in pagina["itens"])
        cursor = pagina["proximo_cursor"]
        voltas += 1
        if cursor is None:
            break
        assert voltas < 10

    assert len(vistos) == 3
    assert len(set(vistos)) == 3


def test_filtro_por_regiao(como_funcionario, rede):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    base = f"/v1/snapshots/{snap['id']}/unidades"

    centro = como_funcionario.get(f"{base}?regiao=centro-oeste").json()
    assert centro["total_na_pagina"] == 2
    assert all(u["regiao"] == "Centro-Oeste" for u in centro["itens"])

    # Quem ainda manda UF, como no CP3, recebe a regiao dela.
    assert como_funcionario.get(f"{base}?regiao=sp").json()["total_na_pagina"] == 1
    assert como_funcionario.get(f"{base}?regiao=DF").json()["total_na_pagina"] == 2

    assert como_funcionario.get(f"{base}?regiao=Atlantida").json()["itens"] == []


def test_filtro_por_unidade(como_funcionario, rede):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    uma = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?unidade_id={rede['b']}"
    ).json()
    assert [u["unidade_id"] for u in uma["itens"]] == [rede["b"]]
    assert uma["itens"][0]["codigo"] == "loja-taguatinga"


def test_posicao_do_ranking_vem_gravada(como_funcionario, rede):
    """A ordem nao pode depender de quem leu nem de como paginou."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    itens = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?limite=100"
    ).json()["itens"]
    por_posicao = {u["posicao"]: u["emissao_kg_co2e"] for u in itens}

    assert por_posicao[1] == "127.800"
    assert por_posicao[3] == "42.600"


# --------------------------------------------------------------------
# CA-06: comparacao
# --------------------------------------------------------------------


def test_comparacao_com_tres_elegiveis(como_funcionario, rede):
    """Mediana de 42,600, 63,900 e 127,800 = 63,900."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert comp["disponivel"] is True
    assert comp["elegiveis"] == 3
    assert comp["mediana_kg_co2e"] == "63.900"
    assert comp["linhas"][0]["unidade_id"] == rede["c"]


def test_comparacao_indisponivel_com_poucas_unidades(como_funcionario, rede):
    """Fevereiro tem uma unidade so: nao ha base de comparacao."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-02"}
    ).json()["snapshot"]

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert comp["disponivel"] is False
    assert "3 unidades" in comp["motivo"]
    assert comp["linhas"] == []


def test_alerta_em_desvio_grande(como_funcionario, rede):
    """127,800 contra mediana 63,900 = +100%: passa dos 50%."""
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    por_id = {linha["unidade_id"]: linha for linha in comp["linhas"]}
    assert por_id[rede["c"]]["desvio_percentual"] == "100.00"
    assert por_id[rede["c"]]["alerta"] is True
    assert por_id[rede["a"]]["alerta"] is False


# --------------------------------------------------------------------
# Isolamento entre empresas
# --------------------------------------------------------------------


def test_snapshot_de_outra_empresa_nao_e_acessivel(
    como_funcionario, como_outra_empresa, rede
):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert como_outra_empresa.get(f"/v1/snapshots/{snap['id']}").status_code == 404
    assert (
        como_outra_empresa.get(
            f"/v1/snapshots/{snap['id']}/unidades"
        ).status_code
        == 404
    )
    assert (
        como_outra_empresa.get(
            f"/v1/snapshots/{snap['id']}/comparacao"
        ).status_code
        == 404
    )


def test_listagem_de_snapshots_nao_mistura(
    como_funcionario, como_outra_empresa, rede
):
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    lista = como_outra_empresa.get("/v1/snapshots").json()
    assert lista["itens"] == []


def test_agregado_vigente_nao_vaza_entre_empresas(
    como_funcionario, como_outra_empresa, rede
):
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    resposta = como_outra_empresa.get("/v1/agregados?competencia=2026-01")
    assert resposta.status_code == 404


def test_empresa_b_gera_o_proprio_snapshot_sem_ver_a_a(
    como_funcionario, como_outra_empresa, rede
):
    """Mesma competencia, empresas diferentes, totais diferentes."""
    como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    unidade_b = _criar_unidade(como_outra_empresa, "Loja da Empresa B", "SP")
    _lancar(como_outra_empresa, unidade_b, "2026-01", "1000")

    snap_b = como_outra_empresa.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert snap_b["total_kg_co2e"] == "42.600"
    assert snap_b["unidades_no_total"] == 1


# --------------------------------------------------------------------
# CA-04 da #48: pendencias e coleta parcial
# --------------------------------------------------------------------


def test_loja_que_nao_lancou_aparece_com_todas_as_fontes_pendentes(
    como_funcionario, rede
):
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-02"}
    ).json()["snapshot"]

    linhas = como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades").json()
    por_id = {u["unidade_id"]: u for u in linhas["itens"]}

    assert por_id[rede["b"]]["emissao_kg_co2e"] == "0.000"
    assert por_id[rede["b"]]["pendencias"] == ["eletricidade"]
    assert por_id[rede["b"]]["coleta_completa"] is False
    assert por_id[rede["a"]]["pendencias"] == []
    assert por_id[rede["a"]]["coleta_completa"] is True


def test_coleta_parcial_marcada_e_fora_da_mediana(como_funcionario, rede):
    """Loja que lancou eletricidade mas devia diesel tambem: parcial."""
    parcial = _criar_unidade(
        como_funcionario,
        "Loja Parcial",
        "RJ",
        fontes_esperadas=("eletricidade", "diesel"),
    )
    _lancar(como_funcionario, parcial, "2026-01", "100")
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    linha = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?unidade_id={parcial}"
    ).json()["itens"][0]
    assert linha["parcial"] is True
    assert linha["pendencias"] == ["diesel"]

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert comp["elegiveis"] == 3
    assert parcial not in {linha["unidade_id"] for linha in comp["linhas"]}


def test_cancelado_some_do_snapshot_e_vira_pendencia(como_funcionario, rede):
    consumo_id = f"{rede['c']}_2026-01_eletricidade"
    resposta = como_funcionario.post(
        f"/v1/consumos/{consumo_id}/cancelar",
        json={"motivo": "lancado na loja errada", "revisao_base": 1},
    )
    assert resposta.status_code == 200, resposta.text

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    assert snap["total_kg_co2e"] == "106.500"

    linha = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?unidade_id={rede['c']}"
    ).json()["itens"][0]
    assert linha["emissao_kg_co2e"] == "0.000"
    assert linha["pendencias"] == ["eletricidade"]


def test_declarar_fonte_esperada_gera_versao_nova(como_funcionario, rede):
    """Nenhum numero mudou, mas a loja passou a dever diesel: o snapshot
    diz outra coisa, e reenviar nao pode devolver o antigo."""
    primeira = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    resposta = como_funcionario.patch(
        f"/v1/unidades/{rede['a']}",
        json={"fontes_esperadas": ["eletricidade", "diesel"]},
    )
    assert resposta.status_code == 200, resposta.text

    segunda = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    assert segunda.status_code == 201
    assert segunda.json()["snapshot"]["versao"] == primeira["versao"] + 1
    assert segunda.json()["snapshot"]["total_kg_co2e"] == primeira["total_kg_co2e"]


def test_snapshot_anterior_ao_cp4_mantem_a_regra_com_que_foi_publicado(
    como_funcionario, rede
):
    """Linhas gravadas sem `coleta_completa` usam a regra antiga
    (ativa e com alguma fonte lancada): reler um relatorio antigo nao
    pode mudar o ranking que ele mostrou."""
    from app.db import colecao_do_tenant
    from tests.conftest import TENANT_A

    parcial = _criar_unidade(
        como_funcionario, "Loja Parcial", "RJ", fontes_esperadas=("eletricidade", "diesel")
    )
    _lancar(como_funcionario, parcial, "2026-01", "100")
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    linhas = (
        colecao_do_tenant(TENANT_A, "snapshots")
        .document(snap["id"])
        .collection("unidades")
    )
    for doc in list(linhas.stream()):
        dados = doc.to_dict()
        for campo in ("codigo", "pendencias", "parcial", "coleta_completa"):
            dados.pop(campo)
        linhas.document(doc.id).set(dados)

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert comp["elegiveis"] == 4

    antiga = como_funcionario.get(
        f"/v1/snapshots/{snap['id']}/unidades?unidade_id={parcial}"
    ).json()["itens"][0]
    assert antiga["codigo"] is None
    assert antiga["pendencias"] == []


def test_unidade_desativada_fica_no_total_mas_fora_da_mediana(como_funcionario, rede):
    """Desativar nao reescreve o passado (o total fica), mas uma loja
    fechada nao serve de referencia para as abertas."""
    resposta = como_funcionario.patch(f"/v1/unidades/{rede['c']}", json={"ativa": False})
    assert resposta.status_code == 200, resposta.text

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    assert snap["total_kg_co2e"] == "234.300"

    comp = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert comp["elegiveis"] == 2
    assert rede["c"] not in {linha["unidade_id"] for linha in comp["linhas"]}


def test_paginas_de_unidades_seguem_o_ranking(como_funcionario):
    """Pagina 1 e o topo do ranking. Seis lojas com emissoes distintas e
    ids aleatorios: se a pagina seguisse o id, a chance de sair na ordem
    certa por acaso seria de 1 em 720."""
    for indice in range(6):
        unidade = _criar_unidade(como_funcionario, f"Loja {indice}", "SP")
        _lancar(como_funcionario, unidade, "2026-01", str(1000 + 100 * indice))
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    posicoes, cursor = [], None
    while True:
        url = f"/v1/snapshots/{snap['id']}/unidades?limite=2"
        pagina = como_funcionario.get(url + (f"&cursor={cursor}" if cursor else "")).json()
        posicoes += [u["posicao"] for u in pagina["itens"]]
        cursor = pagina["proximo_cursor"]
        if not cursor:
            break

    assert posicoes == [1, 2, 3, 4, 5, 6]


# --------------------------------------------------------------------
# Campos do dashboard (#55), conciliados com a #48
# --------------------------------------------------------------------


def test_filtra_unidade_fora_da_primeira_pagina(como_funcionario, rede):
    snapshot = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"}).json()
    path = f"/v1/snapshots/{snapshot['snapshot']['id']}/unidades"
    primeira = como_funcionario.get(path, params={"limite": 1}).json()["itens"][0]
    unidade_id = next(uid for uid in rede.values() if uid != primeira["unidade_id"])
    filtrada = como_funcionario.get(path, params={"unidade_id": unidade_id, "limite": 1}).json()
    assert [item["unidade_id"] for item in filtrada["itens"]] == [unidade_id]
    assert filtrada["proximo_cursor"] is None


def test_completude_congela_fontes_e_distingue_zero_de_ausencia(como_funcionario):
    """Teste do #55 com as regras da #48: regiao IBGE e zero em 3 casas."""
    com_zero = _criar_unidade(
        como_funcionario, "Loja Zero", fontes_esperadas=("eletricidade", "diesel")
    )
    sem_coleta = _criar_unidade(
        como_funcionario, "Loja Ausente", "SP", fontes_esperadas=("eletricidade", "diesel")
    )
    _lancar(como_funcionario, com_zero, "2026-01", "0")
    snapshot = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    base = f"/v1/snapshots/{snapshot['id']}"
    assert snapshot["unidades_pendentes"] == 2
    assert snapshot["regioes_disponiveis"] == ["Centro-Oeste", "Sudeste"]

    itens = como_funcionario.get(base + "/unidades").json()["itens"]
    rows = {row["unidade_id"]: row for row in itens}
    assert rows[com_zero]["fontes_lancadas"] == 1
    assert rows[com_zero]["posicao"] == 1
    assert rows[com_zero]["fontes_esperadas"] == ["diesel", "eletricidade"]
    assert rows[com_zero]["fontes_faltantes"] == ["diesel"]
    assert rows[sem_coleta]["fontes_lancadas"] == 0
    assert rows[sem_coleta]["posicao"] is None
    assert rows[sem_coleta]["emissao_kg_co2e"] == "0.000"
    assert rows[sem_coleta]["fontes_faltantes"] == ["diesel", "eletricidade"]
    assert como_funcionario.get(base + "/comparacao").json()["elegiveis"] == 0

    assert como_funcionario.patch(
        f"/v1/unidades/{com_zero}", json={"fontes_esperadas": ["eletricidade"]}
    ).status_code == 200
    novo = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})
    assert novo.status_code == 201
    assert novo.json()["snapshot"]["unidades_pendentes"] == 1
    # A versao anterior continua dizendo o que dizia.
    assert como_funcionario.get(base).json()["unidades_pendentes"] == 2


def test_loja_sem_lancamento_fica_depois_de_quem_lancou_zero(como_funcionario):
    """Mesmo com codigo que viria antes no desempate, quem nao lancou nada
    vai para o fim e sem posicao; quem lancou zero tem posicao."""
    ausente = _criar_unidade(como_funcionario, "A Ausente")
    zero = _criar_unidade(como_funcionario, "Z Zero")
    _lancar(como_funcionario, zero, "2026-01", "0")
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    itens = como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades").json()["itens"]
    assert [(i["unidade_id"], i["posicao"]) for i in itens] == [(zero, 1), (ausente, None)]


def test_snapshot_antigo_tem_campos_de_completude_nulos(como_funcionario, rede):
    from app.db import colecao_do_tenant
    from tests.conftest import TENANT_A

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    ref = colecao_do_tenant(TENANT_A, "snapshots").document(snap["id"])
    dados = ref.get().to_dict()
    for campo in ("unidades_pendentes", "regioes_disponiveis"):
        dados.pop(campo)
    ref.set(dados)
    for doc in list(ref.collection("unidades").stream()):
        linha = doc.to_dict()
        linha.pop("fontes_esperadas")
        linha.pop("fontes_faltantes")
        ref.collection("unidades").document(doc.id).set(linha)

    relido = como_funcionario.get(f"/v1/snapshots/{snap['id']}").json()
    assert relido["unidades_pendentes"] is None
    assert relido["regioes_disponiveis"] is None
    linha = como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades").json()["itens"][0]
    assert linha["fontes_faltantes"] is None


def test_novo_lancamento_nao_sobrescreve_consumo(como_funcionario):
    """Teste do #55: com o PUT removido (#48 CA-03), quem protege e o POST."""
    uid = _criar_unidade(como_funcionario, "Loja Historico")
    original = _lancar(como_funcionario, uid, "2026-01", "100")
    conflito = como_funcionario.post(
        "/v1/consumos",
        json={
            "unidade_id": uid, "competencia": "2026-01", "fonte_id": "eletricidade",
            "quantidade": "200", "unidade_medida": "kWh",
        },
    )
    assert conflito.status_code == 409
    assert como_funcionario.get(f"/v1/consumos/{original['id']}").json() == original


def test_loja_desativada_nao_conta_como_pendente(como_funcionario):
    """Desativada com lancamento valido fica no total, mas nao cobra coleta."""
    loja = _criar_unidade(
        como_funcionario, "Loja Fechada", fontes_esperadas=("eletricidade", "diesel")
    )
    _lancar(como_funcionario, loja, "2026-01", "1500")
    como_funcionario.patch(f"/v1/unidades/{loja}", json={"ativa": False})
    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]

    assert snap["unidades_pendentes"] == 0
    linha = como_funcionario.get(f"/v1/snapshots/{snap['id']}/unidades").json()["itens"][0]
    assert linha["fontes_faltantes"] == []


def test_mudar_fontes_esperadas_ja_lancadas_gera_versao_nova(como_funcionario):
    """Nenhuma pendencia muda (as duas fontes ja foram lancadas), mas o
    snapshot passa a mostrar outras fontes esperadas: e outra versao."""
    loja = _criar_unidade(
        como_funcionario, "Loja Completa", fontes_esperadas=("eletricidade", "diesel")
    )
    _lancar(como_funcionario, loja, "2026-01", "1500")
    _lancar(como_funcionario, loja, "2026-01", "10", fonte="diesel")
    primeira = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    resposta = como_funcionario.patch(
        f"/v1/unidades/{loja}", json={"fontes_esperadas": ["eletricidade"]}
    )
    assert resposta.status_code == 200
    segunda = como_funcionario.post("/v1/snapshots", json={"competencia": "2026-01"})

    assert segunda.status_code == 201
    assert segunda.json()["snapshot"]["versao"] == primeira.json()["snapshot"]["versao"] + 1
