"""J1 completo: codigo unico, ativa, fontes esperadas e PATCH.

CA-01 da issue #48.
"""

import pytest

pytestmark = pytest.mark.precisa_banco

BASE = {
    "codigo": "asa-norte",
    "nome": "Loja Asa Norte",
    "cidade": "Brasilia",
    "uf": "DF",
}


def _criar(cliente, **mudancas):
    return cliente.post("/v1/unidades", json={**BASE, **mudancas})


# --------------------------------------------------------------------
# Codigo unico por empresa
# --------------------------------------------------------------------


def test_codigo_duplicado_na_mesma_empresa_da_conflito(como_funcionario):
    assert _criar(como_funcionario).status_code == 201

    repetido = _criar(como_funcionario, nome="Outra Loja")
    assert repetido.status_code == 409
    assert "asa-norte" in repetido.json()["detail"]


def test_mesmo_codigo_em_empresas_diferentes_convive(
    como_funcionario, como_outra_empresa
):
    """Unicidade e por empresa, nao global.

    Exigir unicidade global vazaria informacao entre empresas: um 409
    contaria que alguem, em algum lugar, ja usa aquele codigo.
    """
    assert _criar(como_funcionario).status_code == 201
    assert _criar(como_outra_empresa).status_code == 201


def test_codigo_e_normalizado_para_minusculas(como_funcionario):
    criada = _criar(como_funcionario, codigo="ASA-Norte")
    assert criada.json()["codigo"] == "asa-norte"

    # E a normalizacao vale para o conflito: duas grafias, uma loja.
    assert _criar(como_funcionario, codigo="asa-norte").status_code == 409


def test_codigo_e_obrigatorio(como_funcionario):
    corpo = dict(BASE)
    del corpo["codigo"]
    assert como_funcionario.post("/v1/unidades", json=corpo).status_code == 422


@pytest.mark.parametrize("codigo", ["", "   ", "com/barra", "x" * 41])
def test_codigo_invalido_e_recusado(como_funcionario, codigo):
    assert _criar(como_funcionario, codigo=codigo).status_code == 422


def test_codigo_liberado_nao_fica_preso(como_funcionario, banco):
    """Reserva orfa impediria o codigo de ser usado por quem tem direito.

    Simula a falha depois da reserva apagando a unidade na mao, como o
    `liberar` faz, e confere que o codigo volta a ser aceito.
    """
    criada = _criar(como_funcionario).json()

    banco.collection("tenants").document("empresa-a").collection(
        "indice_codigo_unidade"
    ).document("asa-norte").delete()
    banco.collection("tenants").document("empresa-a").collection(
        "unidades"
    ).document(criada["id"]).delete()

    assert _criar(como_funcionario).status_code == 201


# --------------------------------------------------------------------
# Fontes esperadas
# --------------------------------------------------------------------


def test_fontes_esperadas_aceita_as_quatro_aprovadas(como_funcionario):
    criada = _criar(
        como_funcionario,
        fontes_esperadas=["eletricidade", "diesel", "gasolina", "glp"],
    )
    assert criada.status_code == 201
    assert len(criada.json()["fontes_esperadas"]) == 4


def test_fonte_fora_do_catalogo_e_recusada(como_funcionario):
    """O catalogo e fechado: comparabilidade entre inventarios depende disso."""
    recusada = _criar(como_funcionario, fontes_esperadas=["carvao_mineral"])
    assert recusada.status_code == 422


def test_fonte_repetida_e_recusada(como_funcionario):
    recusada = _criar(
        como_funcionario, fontes_esperadas=["diesel", "diesel"]
    )
    assert recusada.status_code == 422


def test_sem_fontes_esperadas_a_lista_vem_vazia(como_funcionario):
    assert _criar(como_funcionario).json()["fontes_esperadas"] == []


# --------------------------------------------------------------------
# PATCH
# --------------------------------------------------------------------


def test_patch_altera_so_o_campo_enviado(como_funcionario):
    """O que distingue PATCH de PUT.

    Campo ausente chega como None; se esse None fosse gravado,
    desativar uma loja apagaria o nome dela.
    """
    criada = _criar(como_funcionario).json()

    alterada = como_funcionario.patch(
        f"/v1/unidades/{criada['id']}", json={"ativa": False}
    )
    assert alterada.status_code == 200

    corpo = alterada.json()
    assert corpo["ativa"] is False
    assert corpo["nome"] == "Loja Asa Norte"
    assert corpo["cidade"] == "Brasilia"
    assert corpo["uf"] == "DF"
    assert corpo["codigo"] == "asa-norte"


def test_patch_preserva_quem_criou(como_funcionario, como_colega):
    criada = _criar(como_funcionario).json()
    alterada = como_colega.patch(
        f"/v1/unidades/{criada['id']}", json={"nome": "Loja Renomeada"}
    ).json()

    assert alterada["criado_por_uid"] == criada["criado_por_uid"]
    assert alterada["atualizado_por_uid"] == "carlos"


def test_patch_sem_campo_nenhum_e_recusado(como_funcionario):
    criada = _criar(como_funcionario).json()
    assert (
        como_funcionario.patch(
            f"/v1/unidades/{criada['id']}", json={}
        ).status_code
        == 422
    )


def test_patch_em_unidade_inexistente_da_404(como_funcionario):
    assert (
        como_funcionario.patch(
            "/v1/unidades/nao-existe", json={"ativa": False}
        ).status_code
        == 404
    )


def test_patch_de_outra_empresa_da_404(como_funcionario, como_outra_empresa):
    criada = _criar(como_funcionario).json()
    assert (
        como_outra_empresa.patch(
            f"/v1/unidades/{criada['id']}", json={"ativa": False}
        ).status_code
        == 404
    )


def test_patch_valida_a_uf(como_funcionario):
    criada = _criar(como_funcionario).json()
    assert (
        como_funcionario.patch(
            f"/v1/unidades/{criada['id']}", json={"uf": "DFF"}
        ).status_code
        == 422
    )


# --------------------------------------------------------------------
# Desativacao bloqueia lancamento novo, mas preserva historico
# --------------------------------------------------------------------


def _lancar(cliente, unidade_id, quantidade="1500", fonte="eletricidade"):
    unidade_medida = {"eletricidade": "kWh", "diesel": "L", "glp": "kg"}[fonte]
    return cliente.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_id,
            "competencia": "2026-01",
            "fonte_id": fonte,
            "quantidade": quantidade,
            "unidade_medida": unidade_medida,
        },
    )


def test_unidade_desativada_nao_aceita_lancamento_novo(como_funcionario):
    criada = _criar(como_funcionario).json()
    como_funcionario.patch(f"/v1/unidades/{criada['id']}", json={"ativa": False})

    recusado = _lancar(como_funcionario, criada["id"])
    assert recusado.status_code == 409
    assert "desativada" in recusado.json()["detail"]


def test_historico_da_unidade_desativada_continua_legivel(como_funcionario):
    """Desativar nao apaga o que ja aconteceu.

    E a diferenca entre encerrar uma loja e fingir que ela nunca
    existiu -- a segunda opcao falsificaria o inventario dos meses em
    que ela operou.
    """
    criada = _criar(como_funcionario).json()
    lancado = _lancar(como_funcionario, criada["id"]).json()

    como_funcionario.patch(f"/v1/unidades/{criada['id']}", json={"ativa": False})

    lido = como_funcionario.get(f"/v1/consumos/{lancado['id']}")
    assert lido.status_code == 200
    assert lido.json()["emissao_kg_co2e"] == lancado["emissao_kg_co2e"]

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    assert snap["total_kg_co2e"] == lancado["emissao_kg_co2e"]


def test_reativar_volta_a_aceitar_lancamento(como_funcionario):
    criada = _criar(como_funcionario).json()
    como_funcionario.patch(f"/v1/unidades/{criada['id']}", json={"ativa": False})
    como_funcionario.patch(f"/v1/unidades/{criada['id']}", json={"ativa": True})

    assert _lancar(como_funcionario, criada["id"]).status_code == 201


def test_fonte_fora_das_esperadas_e_bloqueada(como_funcionario):
    criada = _criar(como_funcionario, fontes_esperadas=["eletricidade"]).json()

    recusado = _lancar(como_funcionario, criada["id"], "100", fonte="diesel")
    assert recusado.status_code == 409
    assert "eletricidade" in recusado.json()["detail"]


def test_sem_fontes_esperadas_nada_e_bloqueado(como_funcionario):
    """Unidades cadastradas antes deste campo nao podem parar de operar.

    Lista vazia significa "ninguem declarou ainda", nao "nenhuma fonte
    permitida".
    """
    criada = _criar(como_funcionario).json()
    assert _lancar(como_funcionario, criada["id"], "100", fonte="diesel").status_code == 201
