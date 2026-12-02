"""Verifica restrições de CORS e exposição de X-Request-ID (CA-04)."""

from app.config import Settings


def test_cors_ignora_wildcard_e_normaliza_barra_final(monkeypatch):
    monkeypatch.setenv(
        "CORS_ORIGINS",
        "*, https://carbontrace-c6fd6.web.app/ , https://carbontrace-c6fd6.firebaseapp.com",
    )
    cfg = Settings()

    assert "*" not in cfg.cors_origins
    assert cfg.cors_origins == [
        "https://carbontrace-c6fd6.web.app",
        "https://carbontrace-c6fd6.firebaseapp.com",
    ]


def test_cors_aceita_origem_configurada_e_expoe_request_id(cliente):
    resposta = cliente.get(
        "/healthz",
        headers={"Origin": "http://localhost:3000"},
    )

    assert resposta.status_code == 200
    assert resposta.headers.get("access-control-allow-origin") == "http://localhost:3000"
    expostos = resposta.headers.get("access-control-expose-headers", "")
    assert "X-Request-ID" in expostos


def test_cors_recusa_origem_nao_autorizada(cliente):
    resposta = cliente.get(
        "/healthz",
        headers={"Origin": "https://origem-nao-autorizada.example"},
    )

    assert resposta.status_code == 200
    assert "access-control-allow-origin" not in resposta.headers

def test_cors_permite_idempotencia_no_preflight_de_consumos(cliente):
    resposta = cliente.options(
        "/v1/consumos",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type,idempotency-key"
            ),
        },
    )

    assert resposta.status_code == 200
    assert (
        resposta.headers["access-control-allow-origin"]
        == "http://localhost:3000"
    )
    permitidos = {
        nome.strip().lower()
        for nome in resposta.headers["access-control-allow-headers"].split(",")
    }
    assert "idempotency-key" in permitidos


def test_cors_preflight_recusa_origem_desconhecida(cliente):
    resposta = cliente.options(
        "/v1/consumos",
        headers={
            "Origin": "https://origem-nao-autorizada.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type,idempotency-key"
            ),
        },
    )

    assert resposta.status_code == 400
    assert "access-control-allow-origin" not in resposta.headers
