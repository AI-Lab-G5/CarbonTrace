"""Empresa errada: o quarto teste de autorizacao de cada rota.

Precisa de dado gravado para ser verificavel -- "barrar acesso ao
registro da empresa A" so prova alguma coisa se o registro existir.
Por isso estes casos usam o duble de Firestore em memoria, e nao o
conjunto puro.

O isolamento aqui e o da aplicacao: dado que mora sob
/tenants/{id}/..., consultado sempre pelo caminho do tenant de quem
chama. A segunda camada -- as regras do Firestore, que barram mesmo
quem falasse direto com o banco -- e verificada contra o emulador pelo
QA, na issue #24.
"""

import pytest

pytestmark = pytest.mark.precisa_banco


@pytest.fixture
def unidade_da_empresa_a(como_funcionario) -> str:
    resposta = como_funcionario.post(
        "/v1/unidades",
        json={
            "codigo": "centro",
            "nome": "Loja Centro",
            "cidade": "Brasilia",
            "uf": "DF",
        },
    )
    assert resposta.status_code == 201
    return resposta.json()["id"]


@pytest.fixture
def consumo_da_empresa_a(como_funcionario, unidade_da_empresa_a) -> str:
    resposta = como_funcionario.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_da_empresa_a,
            "competencia": "2026-01",
            "fonte_id": "eletricidade",
            "quantidade": "1500",
            "unidade_medida": "kWh",
        },
    )
    assert resposta.status_code == 201
    return resposta.json()["id"]


# --------------------------------------------------------------------
# Acesso por ID a recurso de outra empresa
# --------------------------------------------------------------------


def test_unidade_de_outra_empresa_nao_e_acessivel(
    como_outra_empresa, unidade_da_empresa_a
):
    """404 e nao 403: distinguir os dois revelaria quais ids existem."""
    resposta = como_outra_empresa.get(f"/v1/unidades/{unidade_da_empresa_a}")
    assert resposta.status_code == 404


def test_consumo_de_outra_empresa_nao_e_acessivel(
    como_outra_empresa, consumo_da_empresa_a
):
    resposta = como_outra_empresa.get(f"/v1/consumos/{consumo_da_empresa_a}")
    assert resposta.status_code == 404


def test_recalculo_de_consumo_alheio_e_barrado(
    como_outra_empresa, consumo_da_empresa_a
):
    resposta = como_outra_empresa.post(
        f"/v1/consumos/{consumo_da_empresa_a}/recalculo"
    )
    assert resposta.status_code == 404


# --------------------------------------------------------------------
# Listagens nao vazam entre empresas
# --------------------------------------------------------------------


def test_listagem_de_unidades_nao_mistura(como_outra_empresa, unidade_da_empresa_a):
    pagina = como_outra_empresa.get("/v1/unidades").json()
    vistos = {u["id"] for u in pagina["itens"]}
    assert unidade_da_empresa_a not in vistos


def test_listagem_de_consumos_nao_mistura(como_outra_empresa, consumo_da_empresa_a):
    pagina = como_outra_empresa.get("/v1/consumos").json()
    vistos = {c["id"] for c in pagina["itens"]}
    assert consumo_da_empresa_a not in vistos


# --------------------------------------------------------------------
# Escrita cruzada
# --------------------------------------------------------------------


def test_nao_lanca_consumo_em_unidade_alheia(
    como_outra_empresa, unidade_da_empresa_a
):
    """O id da unidade e da empresa A; quem chama e da B.

    A consulta busca a unidade sob o caminho da empresa B, nao encontra,
    e devolve 404 -- o isolamento vem da estrutura, nao de uma checagem
    que alguem poderia esquecer de escrever.
    """
    resposta = como_outra_empresa.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_da_empresa_a,
            "competencia": "2026-01",
            "fonte_id": "eletricidade",
            "quantidade": "100",
            "unidade_medida": "kWh",
        },
    )
    assert resposta.status_code == 404


def test_consolidado_de_outra_empresa_ignora_dados_alheios(
    como_outra_empresa, consumo_da_empresa_a
):
    consolidado = como_outra_empresa.get(
        "/v1/consolidado?competencia=2026-01"
    ).json()
    assert consolidado["total_kg_co2e"] == "0.000"
    assert consolidado["por_unidade"] == []


# --------------------------------------------------------------------
# Revisoes (CA-03 da #48): outra empresa nao le, nao corrige, nao cancela
# --------------------------------------------------------------------


def test_revisoes_de_outra_empresa_nao_sao_acessiveis(
    como_outra_empresa, consumo_da_empresa_a
):
    assert (
        como_outra_empresa.get(f"/v1/consumos/{consumo_da_empresa_a}/revisoes").status_code
        == 404
    )


def test_nao_corrige_lancamento_alheio(
    como_funcionario, como_outra_empresa, consumo_da_empresa_a
):
    resposta = como_outra_empresa.post(
        f"/v1/consumos/{consumo_da_empresa_a}/corrigir",
        json={"quantidade": "1", "unidade_medida": "kWh", "motivo": "x", "revisao_base": 1},
    )
    assert resposta.status_code == 404

    # E o lancamento da A segue intocado.
    intacto = como_funcionario.get(f"/v1/consumos/{consumo_da_empresa_a}").json()
    assert intacto["revisao_atual"] == 1


def test_nao_cancela_lancamento_alheio(
    como_funcionario, como_outra_empresa, consumo_da_empresa_a
):
    resposta = como_outra_empresa.post(
        f"/v1/consumos/{consumo_da_empresa_a}/cancelar",
        json={"motivo": "x", "revisao_base": 1},
    )
    assert resposta.status_code == 404
    assert como_funcionario.get(f"/v1/consumos/{consumo_da_empresa_a}").json()["status"] == "ativo"


# --------------------------------------------------------------------
# Onboarding e empresas (CA-06 da #48)
# --------------------------------------------------------------------


def test_acesso_devolve_a_empresa_de_quem_chama(como_funcionario, como_outra_empresa):
    from tests.conftest import TENANT_A, TENANT_B

    assert como_funcionario.get("/v1/onboarding/acesso").json()["tenant_id"] == TENANT_A
    assert como_outra_empresa.get("/v1/onboarding/acesso").json()["tenant_id"] == TENANT_B


def test_consulta_de_empresa_nao_expoe_dado_de_outra(como_funcionario, como_outra_empresa):
    """A consulta por codigo e aberta a quem esta autenticado (a tela de
    cadastro precisa dela), mas devolve so codigo e nome -- nada do que
    a empresa lancou."""
    from app.db import colecao_global
    from tests.conftest import TENANT_A

    unidade = como_funcionario.post(
        "/v1/unidades",
        json={"codigo": "loja-1", "nome": "Loja", "cidade": "Brasilia", "uf": "DF"},
    ).json()["id"]
    como_funcionario.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade,
            "competencia": "2026-01",
            "fonte_id": "eletricidade",
            "quantidade": "1500",
            "unidade_medida": "kWh",
        },
    )
    colecao_global("empresas").document(TENANT_A).set({"codigo": TENANT_A, "nome": "Empresa A"})

    resposta = como_outra_empresa.get(f"/v1/empresas/{TENANT_A}")
    assert resposta.status_code == 200
    extras = set(resposta.json()) - {"codigo", "nome"}
    assert all(campo.startswith(("criado_", "atualizado_")) for campo in extras), extras


# --------------------------------------------------------------------
# J1 (PATCH), J3 (recalculo por revisao), J4 (snapshots/agregados) e J5 (CSV/PDF)
# Cobertura 100% de isolamento multi-tenant (#47 CA-02)
# --------------------------------------------------------------------


@pytest.fixture
def snapshot_da_empresa_a(como_funcionario, consumo_da_empresa_a) -> str:
    resposta = como_funcionario.post(
        "/v1/snapshots",
        json={"competencia": "2026-01"},
    )
    assert resposta.status_code == 201
    return resposta.json()["snapshot"]["id"]


def test_nao_edita_ou_desativa_unidade_alheia(
    como_funcionario, como_outra_empresa, unidade_da_empresa_a
):
    resposta = como_outra_empresa.patch(
        f"/v1/unidades/{unidade_da_empresa_a}",
        json={"ativa": False, "nome": "Invadida"},
    )
    assert resposta.status_code == 404

    intacta = como_funcionario.get(f"/v1/unidades/{unidade_da_empresa_a}").json()
    assert intacta["ativa"] is True
    assert intacta["nome"] == "Loja Centro"


def test_recalculo_de_revisao_historica_alheia_e_barrado(
    como_outra_empresa, consumo_da_empresa_a
):
    resposta = como_outra_empresa.post(
        f"/v1/consumos/{consumo_da_empresa_a}/recalculo?revisao=1"
    )
    assert resposta.status_code == 404


def test_listagem_de_snapshots_nao_mistura(como_outra_empresa, snapshot_da_empresa_a):
    pagina = como_outra_empresa.get("/v1/snapshots").json()
    vistos = {s["id"] for s in pagina["itens"]}
    assert snapshot_da_empresa_a not in vistos


def test_agregado_vigente_de_outra_empresa_nao_vaza(
    como_outra_empresa, snapshot_da_empresa_a
):
    resposta = como_outra_empresa.get("/v1/agregados?competencia=2026-01")
    assert resposta.status_code == 404


@pytest.mark.parametrize(
    "sufixo",
    [
        "",
        "/unidades",
        "/comparacao",
        "/exportar.csv",
        "/exportar.pdf",
    ],
)
def test_snapshot_e_exportacoes_de_outra_empresa_retornam_404(
    como_outra_empresa, snapshot_da_empresa_a, sufixo
):
    resposta = como_outra_empresa.get(
        f"/v1/snapshots/{snapshot_da_empresa_a}{sufixo}"
    )
    assert resposta.status_code == 404
