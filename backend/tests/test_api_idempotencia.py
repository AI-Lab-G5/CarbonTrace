"""Idempotency-Key com janela de 24h -- CA-02 da issue #48.

As tres regras que o criterio fixa:

1. Mesma chave, mesmo corpo: devolve a resposta anterior, sem gravar.
2. Mesma chave, corpo diferente: 409.
3. Fora da janela de 24h, a chave volta a ser nova.
"""

from datetime import UTC, datetime, timedelta

import pytest

pytestmark = pytest.mark.precisa_banco

CABECALHO = "Idempotency-Key"

UNIDADE = {
    "codigo": "asa-norte",
    "nome": "Loja Asa Norte",
    "cidade": "Brasilia",
    "uf": "DF",
}


def _contar_unidades(banco) -> int:
    return len(
        list(
            banco.collection("tenants")
            .document("empresa-a")
            .collection("unidades")
            .stream()
        )
    )


# --------------------------------------------------------------------
# Regra 1: reenvio devolve a resposta anterior
# --------------------------------------------------------------------


def test_reenvio_devolve_a_mesma_unidade(como_funcionario, banco):
    """O reenvio de rede: o servidor gravou, o cliente nao soube.

    Sem a chave, o segundo envio daria 409 (codigo ja usado) -- um erro
    mostrado a quem nao errou. Com ela, devolve o que ja foi criado.
    """
    cabecalhos = {CABECALHO: "abc-123"}
    primeiro = como_funcionario.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)
    segundo = como_funcionario.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)

    assert primeiro.status_code == 201
    assert segundo.status_code == 201
    assert segundo.json()["id"] == primeiro.json()["id"]
    assert _contar_unidades(banco) == 1


def test_sem_chave_o_reenvio_e_um_conflito_de_verdade(como_funcionario):
    """Sem o cabecalho, vale a regra de unicidade do CA-01.

    Este teste existe para provar que o caso acima nao passa por
    acaso: e a chave que faz a diferenca.
    """
    assert como_funcionario.post("/v1/unidades", json=UNIDADE).status_code == 201
    assert como_funcionario.post("/v1/unidades", json=UNIDADE).status_code == 409


def test_ordem_dos_campos_nao_importa(como_funcionario, banco):
    """Dois JSON com as mesmas chaves em ordem diferente sao o mesmo pedido."""
    cabecalhos = {CABECALHO: "ordem"}
    invertido = dict(reversed(list(UNIDADE.items())))

    como_funcionario.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)
    segundo = como_funcionario.post("/v1/unidades", json=invertido, headers=cabecalhos)

    assert segundo.status_code == 201
    assert _contar_unidades(banco) == 1


def test_reenvio_de_lancamento_nao_grava_de_novo(como_funcionario, banco):
    unidade = como_funcionario.post("/v1/unidades", json=UNIDADE).json()
    lancamento = {
        "unidade_id": unidade["id"],
        "competencia": "2026-01",
        "fonte_id": "eletricidade",
        "quantidade": "1500",
        "unidade_medida": "kWh",
    }
    cabecalhos = {CABECALHO: "lanc-1"}

    primeiro = como_funcionario.post("/v1/consumos", json=lancamento, headers=cabecalhos)
    segundo = como_funcionario.post("/v1/consumos", json=lancamento, headers=cabecalhos)

    assert primeiro.json() == segundo.json()
    # A data de alteracao e a prova de que nada foi regravado: se o
    # segundo pedido tivesse escrito, ela teria mudado ou sido carimbada
    # de novo.
    assert segundo.json()["atualizado_em"] == primeiro.json()["atualizado_em"]


# --------------------------------------------------------------------
# Regra 2: mesma chave, corpo diferente
# --------------------------------------------------------------------


def test_mesma_chave_com_corpo_diferente_da_conflito(como_funcionario):
    """Quase sempre defeito de cliente: a chave reaproveitada.

    Devolver a resposta antiga aqui faria o chamador acreditar que
    gravou algo que nao gravou.
    """
    cabecalhos = {CABECALHO: "reaproveitada"}
    como_funcionario.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)

    diferente = como_funcionario.post(
        "/v1/unidades",
        json={**UNIDADE, "nome": "Outro Nome"},
        headers=cabecalhos,
    )
    assert diferente.status_code == 409
    assert "outro conteudo" in diferente.json()["detail"]


# --------------------------------------------------------------------
# Escopo: tenant + uid + operacao + recurso
# --------------------------------------------------------------------


def test_mesma_chave_em_outra_empresa_nao_colide(
    como_funcionario, como_outra_empresa
):
    """A chave nunca e procurada sozinha, so dentro do escopo.

    Sem isso, uma empresa poderia ler a resposta de outra adivinhando a
    chave -- ou ser bloqueada por um 409 de um pedido que nao e dela.
    """
    cabecalhos = {CABECALHO: "igual-nas-duas"}
    a = como_funcionario.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)
    b = como_outra_empresa.post("/v1/unidades", json=UNIDADE, headers=cabecalhos)

    assert a.status_code == 201
    assert b.status_code == 201
    assert a.json()["id"] != b.json()["id"]


def _lancamento(unidade_id, quantidade="1500"):
    return {
        "unidade_id": unidade_id,
        "competencia": "2026-01",
        "fonte_id": "eletricidade",
        "quantidade": quantidade,
        "unidade_medida": "kWh",
    }


def test_mesma_chave_de_outro_usuario_nao_colide(como_funcionario, como_colega):
    """O uid faz parte do escopo, e so ele distingue os dois pedidos aqui.

    Mesma empresa, mesmo lancamento, mesma chave, mesmo corpo -- tudo
    igual, menos quem envia. Com o uid no escopo, o pedido do colega e
    novo: corre, encontra o lancamento da Ana ja criado e recebe 409.
    Sem o uid, ele encontraria o registro da Ana e receberia de volta a
    criacao DELA, como se ele mesmo tivesse lancado.

    Historico: a primeira versao trocava o codigo da unidade entre os
    pedidos e passava por outro motivo; a segunda usava PUT, que deixou
    de existir no CP4.
    """
    unidade = como_funcionario.post("/v1/unidades", json=UNIDADE).json()
    cabecalhos = {CABECALHO: "igual-nos-dois"}
    corpo = _lancamento(unidade["id"])

    da_ana = como_funcionario.post("/v1/consumos", json=corpo, headers=cabecalhos)
    do_colega = como_colega.post("/v1/consumos", json=corpo, headers=cabecalhos)

    assert da_ana.status_code == 201
    assert do_colega.status_code == 409, "o colega recebeu a resposta da Ana"

# --------------------------------------------------------------------
# Regra 3: janela de 24h
# --------------------------------------------------------------------


def test_fora_da_janela_a_chave_volta_a_ser_nova(como_funcionario, banco):
    """Reenvio de ontem nao e reenvio: e um pedido novo.

    Mesma chave em duas correcoes com corpos diferentes. Dentro da
    janela, a segunda e 409 (chave reaproveitada). Fora dela, a chave
    nao existe mais e a segunda correcao corre normalmente -- e so a
    expiracao explica a diferenca.
    """
    unidade = como_funcionario.post("/v1/unidades", json=UNIDADE).json()
    criado = como_funcionario.post("/v1/consumos", json=_lancamento(unidade["id"])).json()
    url = f"/v1/consumos/{criado['id']}/corrigir"
    cabecalhos = {CABECALHO: "vencida"}

    def corpo(quantidade, base):
        return {
            "quantidade": quantidade,
            "unidade_medida": "kWh",
            "motivo": "x",
            "revisao_base": base,
        }

    assert como_funcionario.post(url, json=corpo("1000", 1), headers=cabecalhos).status_code == 200

    dentro = como_funcionario.post(url, json=corpo("500", 2), headers=cabecalhos)
    assert dentro.status_code == 409, "dentro da janela, corpo diferente e conflito"

    # Envelhece o registro direto no banco, em vez de esperar 24h.
    registros = (
        banco.collection("tenants").document("empresa-a").collection("idempotencia")
    )
    for doc in registros.stream():
        dados = doc.to_dict()
        dados["expira_em"] = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
        registros.document(doc.id).set(dados)

    fora = como_funcionario.post(url, json=corpo("500", 2), headers=cabecalhos)
    assert fora.status_code == 200
    assert fora.json()["revisao_atual"] == 3
    assert fora.json()["emissao_kg_co2e"] == "21.300"

def test_janela_e_de_24_horas():
    from app.services.idempotencia import JANELA

    assert JANELA == timedelta(hours=24)


# --------------------------------------------------------------------
# Validacao do cabecalho
# --------------------------------------------------------------------


def test_chave_vazia_e_recusada(como_funcionario):
    recusada = como_funcionario.post(
        "/v1/unidades", json=UNIDADE, headers={CABECALHO: "   "}
    )
    assert recusada.status_code == 400


def test_chave_longa_demais_e_recusada(como_funcionario):
    recusada = como_funcionario.post(
        "/v1/unidades", json=UNIDADE, headers={CABECALHO: "x" * 201}
    )
    assert recusada.status_code == 400


def test_chave_com_barra_nao_quebra_o_caminho(como_funcionario):
    """A chave e escolhida pelo cliente; o id do registro e um resumo dela."""
    aceita = como_funcionario.post(
        "/v1/unidades", json=UNIDADE, headers={CABECALHO: "a/b/c"}
    )
    assert aceita.status_code == 201
