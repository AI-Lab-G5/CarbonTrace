"""Os quatro testes de autorizacao, para cada rota protegida.

Exigencia do guia do CP2: sem token, token expirado, papel errado e
empresa errada. Os tres primeiros nao tocam no Firestore e rodam em
qualquer CI. O quarto precisa de dado gravado para ser verificavel e
esta em test_isolamento_tenant.py, com o emulador.

As rotas publicas (/healthz e /readyz) entram aqui tambem, para provar
que continuam abertas -- uma excecao nao declarada e tao perigosa
quanto uma rota desprotegida.
"""

import pytest
from fastapi.testclient import TestClient

# (metodo, caminho, corpo) de toda rota que exige autenticacao.
ROTAS_PROTEGIDAS = [
    ("GET", "/v1/unidades", None),
    ("GET", "/v1/unidades/abc123", None),
    (
        "POST",
        "/v1/unidades",
        {"codigo": "l1", "nome": "Loja", "cidade": "Brasilia", "uf": "DF"},
    ),
    ("PATCH", "/v1/unidades/abc123", {"ativa": False}),
    ("GET", "/v1/fontes", None),
    ("GET", "/v1/fontes/versoes", None),
    ("GET", "/v1/fontes/versoes/v1", None),
    ("GET", "/v1/consumos", None),
    ("GET", "/v1/consumos/abc123", None),
    (
        "POST",
        "/v1/consumos",
        {
            "unidade_id": "abc123",
            "competencia": "2026-01",
            "fonte_id": "eletricidade",
            "quantidade": "1500",
            "unidade_medida": "kWh",
        },
    ),
    ("POST", "/v1/consumos/abc123/recalculo", None),
    ("POST", "/v1/consumos/abc123/recalculo?revisao=1", None),
    ("GET", "/v1/consumos/abc123/revisoes", None),
    (
        "POST",
        "/v1/consumos/abc123/corrigir",
        {"quantidade": "1", "unidade_medida": "kWh", "motivo": "x", "revisao_base": 1},
    ),
    ("POST", "/v1/consumos/abc123/cancelar", {"motivo": "x", "revisao_base": 1}),
    ("GET", "/v1/consolidado?competencia=2026-01", None),
    ("POST", "/v1/snapshots", {"competencia": "2026-01"}),
    ("GET", "/v1/snapshots", None),
    ("GET", "/v1/snapshots/2026-01_v001", None),
    ("GET", "/v1/snapshots/2026-01_v001/unidades", None),
    ("GET", "/v1/snapshots/2026-01_v001/comparacao", None),
    ("GET", "/v1/snapshots/2026-01_v001/exportar.csv", None),
    ("GET", "/v1/snapshots/2026-01_v001/exportar.pdf", None),
    ("GET", "/v1/agregados?competencia=2026-01", None),
    ("GET", "/v1/onboarding/acesso", None),
]

# Rotas que exigem token valido mas NAO exigem empresa: sao o caminho de
# quem ainda esta entrando no sistema (abrir a propria empresa, resgatar
# um convite, conferir se um codigo esta livre). Ficam numa lista a parte
# porque, nelas, "sem empresa" e o caso normal e nao um 403.
ROTAS_DE_IDENTIDADE = [
    ("POST", "/v1/empresas", {"codigo": "nova-empresa", "nome": "Nova"}),
    ("GET", "/v1/empresas/nova-empresa", None),
    ("POST", "/v1/onboarding/resgate", {"convite": "x" * 40}),
]

ROTAS_PUBLICAS = ["/healthz", "/readyz"]


@pytest.mark.parametrize(
    "firestore,auth,esperado",
    [
        (None, None, False),
        (None, "localhost:9099", True),
        ("localhost:8080", None, True),
        ("localhost:8080", "localhost:9099", True),
    ],
)
def test_healthz_informa_uso_de_qualquer_emulador(cliente, monkeypatch, firestore, auth, esperado):
    from app.config import settings

    monkeypatch.setattr(settings, "firestore_emulator_host", firestore)
    monkeypatch.setattr(settings, "auth_emulator_host", auth)
    assert cliente.get("/healthz").json()["emulador"] is esperado


def _chamar(cliente: TestClient, metodo: str, caminho: str, corpo):
    return cliente.request(metodo, caminho, json=corpo)


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_PROTEGIDAS)
def test_sem_token_e_barrado(cliente, metodo, caminho, corpo):
    resposta = _chamar(cliente, metodo, caminho, corpo)
    assert resposta.status_code == 401, (
        f"{metodo} {caminho} respondeu {resposta.status_code} sem token."
    )


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_PROTEGIDAS)
def test_token_expirado_e_barrado(com_token_expirado, metodo, caminho, corpo):
    resposta = _chamar(com_token_expirado, metodo, caminho, corpo)
    assert resposta.status_code == 401
    assert "expirado" in resposta.json()["detail"].lower()


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_PROTEGIDAS)
def test_papel_errado_e_barrado(com_papel_errado, metodo, caminho, corpo):
    resposta = _chamar(com_papel_errado, metodo, caminho, corpo)
    assert resposta.status_code == 403, (
        f"{metodo} {caminho} respondeu {resposta.status_code} com papel invalido."
    )


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_PROTEGIDAS)
def test_usuario_sem_empresa_e_barrado(sem_empresa, metodo, caminho, corpo):
    """Token legitimo de quem ainda nao foi vinculado a uma empresa.

    Sem este caso, um usuario recem-criado cairia no caminho de consulta
    com tenant None e o comportamento seria indefinido.
    """
    resposta = _chamar(sem_empresa, metodo, caminho, corpo)
    assert resposta.status_code == 403


@pytest.mark.parametrize("caminho", ROTAS_PUBLICAS)
def test_rotas_publicas_respondem_sem_token(cliente, caminho):
    resposta = cliente.get(caminho)
    assert resposta.status_code in (200, 503), (
        f"{caminho} deveria ser publica, respondeu {resposta.status_code}."
    )


def test_bearer_vazio_e_barrado(cliente):
    resposta = cliente.get("/v1/unidades", headers={"Authorization": "Bearer "})
    assert resposta.status_code == 401


def test_esquema_errado_e_barrado(cliente):
    """Basic no lugar de Bearer."""
    resposta = cliente.get("/v1/unidades", headers={"Authorization": "Basic YWJjOjEyMw=="})
    assert resposta.status_code == 401


# --------------------------------------------------------------------
# Rotas so de identidade
# --------------------------------------------------------------------


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_DE_IDENTIDADE)
def test_rota_de_identidade_sem_token_e_barrada(cliente, metodo, caminho, corpo):
    assert _chamar(cliente, metodo, caminho, corpo).status_code == 401


@pytest.mark.parametrize("metodo,caminho,corpo", ROTAS_DE_IDENTIDADE)
def test_rota_de_identidade_com_token_expirado_e_barrada(
    com_token_expirado, metodo, caminho, corpo
):
    resposta = _chamar(com_token_expirado, metodo, caminho, corpo)
    assert resposta.status_code == 401
    assert "expirado" in resposta.json()["detail"].lower()


# --------------------------------------------------------------------
# Completude: nenhuma rota fica fora das listas
# --------------------------------------------------------------------


def test_toda_rota_da_aplicacao_esta_declarada():
    """Rota nova que ninguem declarou aqui quebra a suite.

    Sem isto, a matriz acima so protege as rotas de que alguem lembrou:
    uma rota nova sem dependencia de autenticacao passaria por todos os
    testes, porque nenhum deles a chamaria.
    """
    from fastapi.routing import APIRoute

    from app.main import app

    declaradas = [
        (metodo, caminho.split("?")[0])
        for metodo, caminho, _ in ROTAS_PROTEGIDAS + ROTAS_DE_IDENTIDADE
    ] + [("GET", caminho) for caminho in ROTAS_PUBLICAS]

    faltando = []
    for rota in app.routes:
        if not isinstance(rota, APIRoute):
            continue  # /docs, /openapi.json: gerados pelo FastAPI
        for metodo in rota.methods - {"HEAD", "OPTIONS"}:
            coberta = any(
                metodo == m and rota.path_regex.match(caminho) for m, caminho in declaradas
            )
            if not coberta:
                faltando.append(f"{metodo} {rota.path}")

    assert faltando == [], f"Rotas sem declaracao de acesso: {faltando}"
