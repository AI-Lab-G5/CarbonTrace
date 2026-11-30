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


# --------------------------------------------------------------------
# Correcao retroativa
# --------------------------------------------------------------------


def _corrigir(cliente, consumo_id, quantidade="1000", base=1, motivo="leitura errada", **extra):
    return cliente.post(
        f"/v1/consumos/{consumo_id}/corrigir",
        json={
            "quantidade": quantidade,
            "unidade_medida": "kWh",
            "motivo": motivo,
            "revisao_base": base,
            **extra,
        },
    )


@pytest.fixture
def consumo(como_funcionario, unidade):
    return como_funcionario.post("/v1/consumos", json=_lancamento(unidade, "1500")).json()


def test_correcao_grava_a_revisao_2(como_funcionario, consumo):
    """1500 kWh corrigido para 1000 kWh: 63,900 vira 42,600."""
    corrigido = _corrigir(como_funcionario, consumo["id"])
    assert corrigido.status_code == 200
    assert corrigido.json()["revisao_atual"] == 2
    assert corrigido.json()["emissao_kg_co2e"] == "42.600"


def test_correcao_preserva_a_revisao_anterior(como_funcionario, consumo):
    """O ponto das revisoes: o valor antigo continua consultavel."""
    _corrigir(como_funcionario, consumo["id"])

    historico = como_funcionario.get(f"/v1/consumos/{consumo['id']}/revisoes").json()
    revisoes = {r["revisao"]: r for r in historico["itens"]}

    assert revisoes[1]["emissao_kg_co2e"] == "63.900"
    assert revisoes[1]["tipo"] == "criacao"
    assert revisoes[2]["emissao_kg_co2e"] == "42.600"
    assert revisoes[2]["tipo"] == "correcao"
    assert revisoes[2]["motivo"] == "leitura errada"


def test_revisao_base_desatualizada_da_409(como_funcionario, consumo):
    """Duas pessoas abriram a revisao 1; a segunda a enviar perde.

    Se a segunda correcao fosse aceita, apagaria a primeira sem que
    ninguem soubesse -- exatamente o que o controle otimista impede.
    """
    assert _corrigir(como_funcionario, consumo["id"], "1000", base=1).status_code == 200

    atrasada = _corrigir(como_funcionario, consumo["id"], "2000", base=1)
    assert atrasada.status_code == 409
    assert "revisao atual e 2" in atrasada.json()["detail"]

    # A primeira correcao continua de pe.
    atual = como_funcionario.get(f"/v1/consumos/{consumo['id']}").json()
    assert atual["emissao_kg_co2e"] == "42.600"


def test_correcoes_em_sequencia_avancam_a_base(como_funcionario, consumo):
    _corrigir(como_funcionario, consumo["id"], "1000", base=1)
    terceira = _corrigir(como_funcionario, consumo["id"], "500", base=2)
    assert terceira.status_code == 200
    assert terceira.json()["revisao_atual"] == 3


def test_correcao_mantem_a_versao_do_fator(como_funcionario, unidade, banco):
    """Corrigir a quantidade nao troca a metodologia.

    Cenario: lancamento de 2025-06 feito com a v1. Depois, uma versao
    nova (v1b) e publicada cobrindo o mesmo mes, com outro fator. A
    correcao tem de continuar na v1 -- senao, consertar um erro de
    digitacao trocaria o fator sem ninguem pedir.

    A primeira versao deste teste so lancava em 2025 e corrigia. Para
    2025 o fator "vigente" ja e a v1, entao usar a versao do lancamento
    ou a vigente dava o mesmo numero, e o teste passava mesmo com o
    codigo errado. A mutacao mostrou.
    """
    antigo = como_funcionario.post(
        "/v1/consumos", json=_lancamento(unidade, "1500", competencia="2025-06")
    ).json()
    assert antigo["fator_versao"] == "v1"
    assert antigo["emissao_kg_co2e"] == "57.750"

    fatores = banco.collection("fatores")
    v1b = fatores.document("v1").get().to_dict()
    v1b["vigencia_inicio"] = "2025-06"
    for fator in v1b["fatores"]:
        if fator["fonte_id"] == "eletricidade":
            fator["kg_co2e_por_unidade"] = "0.0500"
    fatores.document("v1b").set(v1b)

    # Confirma que o cenario e o que diz ser: um lancamento NOVO em
    # 2025-06 agora pegaria a v1b.
    novo = como_funcionario.post(
        "/v1/consumos",
        json=_lancamento(unidade, "1000", competencia="2025-06", fonte="diesel"),
    ).json()
    assert novo["fator_versao"] == "v1b"

    corrigido = _corrigir(como_funcionario, antigo["id"], "1000").json()
    assert corrigido["fator_versao"] == "v1"
    assert corrigido["emissao_kg_co2e"] == "38.500"  # 1000 x 0,0385, e nao 1000 x 0,0500

def test_correcao_registra_autoria_e_preserva_quem_criou(
    como_funcionario, como_colega, consumo
):
    corrigido = _corrigir(como_colega, consumo["id"]).json()
    assert corrigido["criado_por_uid"] == "ana"
    assert corrigido["atualizado_por_uid"] == "carlos"


def test_motivo_e_obrigatorio(como_funcionario, consumo):
    assert _corrigir(como_funcionario, consumo["id"], motivo="").status_code == 422
    assert _corrigir(como_funcionario, consumo["id"], motivo="   ").status_code == 422


def test_correcao_sem_revisao_base_e_recusada(como_funcionario, consumo):
    resposta = como_funcionario.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={"quantidade": "1000", "unidade_medida": "kWh", "motivo": "x"},
    )
    assert resposta.status_code == 422


def test_correcao_com_unidade_incompativel_da_422(como_funcionario, consumo):
    resposta = como_funcionario.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={"quantidade": "10", "unidade_medida": "L", "motivo": "x", "revisao_base": 1},
    )
    assert resposta.status_code == 422


def test_correcao_recusada_nao_grava_revisao(como_funcionario, consumo, banco):
    """Falhou a conferencia, nada muda: nem lancamento, nem historico."""
    _corrigir(como_funcionario, consumo["id"], "1000", base=1)
    _corrigir(como_funcionario, consumo["id"], "2000", base=1)  # 409

    assert len(_revisoes_gravadas(banco, consumo["id"])) == 2


def test_correcao_de_outra_empresa_da_404(como_outra_empresa, consumo):
    assert _corrigir(como_outra_empresa, consumo["id"]).status_code == 404


def test_correcao_idempotente_nao_cria_duas_revisoes(como_funcionario, consumo, banco):
    cabecalhos = {"Idempotency-Key": "corr-1"}
    corpo = {"quantidade": "1000", "unidade_medida": "kWh", "motivo": "x", "revisao_base": 1}
    url = f"/v1/consumos/{consumo['id']}/corrigir"

    primeira = como_funcionario.post(url, json=corpo, headers=cabecalhos)
    segunda = como_funcionario.post(url, json=corpo, headers=cabecalhos)

    # Sem a chave, a segunda daria 409 (base 1, atual 2). Com ela,
    # devolve a correcao ja feita.
    assert primeira.status_code == segunda.status_code == 200
    assert segunda.json() == primeira.json()
    assert len(_revisoes_gravadas(banco, consumo["id"])) == 2


# --------------------------------------------------------------------
# Cancelamento logico
# --------------------------------------------------------------------


def _cancelar(cliente, consumo_id, base=1, motivo="lancado na unidade errada"):
    return cliente.post(
        f"/v1/consumos/{consumo_id}/cancelar",
        json={"motivo": motivo, "revisao_base": base},
    )


def test_cancelar_grava_revisao_com_status_cancelado(como_funcionario, consumo):
    cancelado = _cancelar(como_funcionario, consumo["id"])
    assert cancelado.status_code == 200
    assert cancelado.json()["status"] == "cancelado"
    assert cancelado.json()["revisao_atual"] == 2


def test_cancelamento_nao_apaga_nada(como_funcionario, consumo):
    """Logico: o lancamento e o historico continuam la."""
    _cancelar(como_funcionario, consumo["id"])

    lido = como_funcionario.get(f"/v1/consumos/{consumo['id']}")
    assert lido.status_code == 200
    assert lido.json()["emissao_kg_co2e"] == "63.900"

    historico = como_funcionario.get(f"/v1/consumos/{consumo['id']}/revisoes").json()
    revisoes = {r["revisao"]: r for r in historico["itens"]}
    assert revisoes[1]["status"] == "ativo"
    assert revisoes[2]["tipo"] == "cancelamento"
    assert revisoes[2]["status"] == "cancelado"
    assert revisoes[2]["emissao_kg_co2e"] == "63.900"
    assert revisoes[2]["motivo"] == "lancado na unidade errada"


def test_cancelado_nao_aceita_correcao(como_funcionario, consumo):
    _cancelar(como_funcionario, consumo["id"])
    recusada = _corrigir(como_funcionario, consumo["id"], base=2)
    assert recusada.status_code == 409
    assert "cancelado" in recusada.json()["detail"]


def test_cancelado_nao_pode_ser_cancelado_de_novo(como_funcionario, consumo):
    _cancelar(como_funcionario, consumo["id"])
    assert _cancelar(como_funcionario, consumo["id"], base=2).status_code == 409


def test_chave_de_cancelado_continua_reservada(como_funcionario, unidade, consumo):
    """Cancelar nao libera a combinacao para um lancamento novo.

    Se liberasse, cancelar e lancar de novo viraria um jeito de
    contornar a correcao -- e o historico de revisoes da combinacao se
    partiria em dois documentos sem ligacao entre si.
    """
    _cancelar(como_funcionario, consumo["id"])

    novo = como_funcionario.post("/v1/consumos", json=_lancamento(unidade, "1500"))
    assert novo.status_code == 409
    assert "cancelado" in novo.json()["detail"]


def test_cancelar_com_base_desatualizada_da_409(como_funcionario, consumo):
    _corrigir(como_funcionario, consumo["id"], base=1)
    assert _cancelar(como_funcionario, consumo["id"], base=1).status_code == 409


def test_cancelar_exige_motivo(como_funcionario, consumo):
    assert _cancelar(como_funcionario, consumo["id"], motivo="").status_code == 422


def test_cancelar_de_outra_empresa_da_404(como_outra_empresa, consumo):
    assert _cancelar(como_outra_empresa, consumo["id"]).status_code == 404


# --------------------------------------------------------------------
# Recalculo de revisao historica
# --------------------------------------------------------------------


def _recalcular(cliente, consumo_id, revisao=None):
    url = f"/v1/consumos/{consumo_id}/recalculo"
    if revisao is not None:
        url += f"?revisao={revisao}"
    return cliente.post(url)


def test_recalcula_a_revisao_anterior_a_correcao(como_funcionario, consumo):
    """O numero de antes da correcao continua reproduzivel."""
    _corrigir(como_funcionario, consumo["id"], "1000")

    antes = _recalcular(como_funcionario, consumo["id"], revisao=1)
    assert antes.status_code == 200
    assert antes.json()["revisao"] == 1
    assert antes.json()["emissao_kg_co2e"] == "63.900"

    depois = _recalcular(como_funcionario, consumo["id"], revisao=2)
    assert depois.json()["emissao_kg_co2e"] == "42.600"


def test_recalcula_revisao_de_lancamento_cancelado(como_funcionario, consumo):
    _cancelar(como_funcionario, consumo["id"])
    for numero in (1, 2):
        assert _recalcular(como_funcionario, consumo["id"], revisao=numero).status_code == 200


def test_recalculo_sem_revisao_confere_o_atual(como_funcionario, consumo):
    _corrigir(como_funcionario, consumo["id"], "1000")
    atual = _recalcular(como_funcionario, consumo["id"])
    assert atual.status_code == 200
    assert atual.json()["revisao_atual"] == 2
    assert atual.json()["emissao_kg_co2e"] == "42.600"


def test_revisao_inexistente_da_404(como_funcionario, consumo):
    assert _recalcular(como_funcionario, consumo["id"], revisao=9).status_code == 404


def test_recalculo_divergente_e_500(como_funcionario, consumo, banco):
    """Se alguem adulterar o numero gravado de uma revisao, o recalculo denuncia."""
    _corrigir(como_funcionario, consumo["id"], "1000")
    revisoes = (
        banco.collection("tenants").document("empresa-a").collection("consumos")
        .document(consumo["id"]).collection("revisoes")
    )
    adulterada = revisoes.document("0001").get().to_dict()
    adulterada["emissao_kg_co2e"] = "99.999"
    revisoes.document("0001").set(adulterada)

    assert _recalcular(como_funcionario, consumo["id"], revisao=1).status_code == 500
    assert _recalcular(como_funcionario, consumo["id"], revisao=2).status_code == 200
