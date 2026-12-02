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
