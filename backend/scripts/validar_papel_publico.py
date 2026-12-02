"""Smoke público de papel: conta B existente, sem imprimir tokens."""

import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import firebase_admin
from firebase_admin import auth, credentials

PROJETO = "carbontrace-c6fd6"
API = "https://carbontrace-api-tyn2.onrender.com"
PAPEL_TESTE = "qa_sem_permissao"

assert not os.environ.get("FIREBASE_AUTH_EMULATOR_HOST"), (
    "Este teste usa a API pública. Remova a configuração de emulador."
)

chave = Path(os.environ["CARBONTRACE_ADMIN_KEY"]).expanduser()
identificacao = json.loads(chave.read_text())
assert identificacao.get("project_id") == PROJETO
assert identificacao.get("client_email") == (
    f"carbontrace-api-runtime@{PROJETO}.iam.gserviceaccount.com"
)

config = {}
for linha in Path("frontend/.env.production.local").read_text().splitlines():
    nome, separador, valor = linha.strip().partition("=")
    if separador and not nome.startswith("#"):
        config[nome.strip()] = valor.strip().strip('"').strip("'")

assert config.get("VITE_FIREBASE_PROJECT_ID") == PROJETO
api_key = config.get("VITE_FIREBASE_API_KEY")
assert api_key, "API key Web não encontrada na configuração local."

app = firebase_admin.initialize_app(
    credentials.Certificate(str(chave)),
    options={"projectId": PROJETO},
)
usuario = auth.get_user_by_email(os.environ["CARBONTRACE_EMAIL_B"].strip())
originais = dict(usuario.custom_claims or {})

assert originais.get("tenant_id") == "empresa-b", (
    "A conta informada não pertence à empresa-b."
)
assert originais.get("papel") == "funcionario"
assert usuario.email_verified, "A conta de teste precisa ter e-mail verificado."
assert not usuario.disabled, "A conta de teste está desativada."


def chamar(metodo, url, dados=None, token=None):
    headers = {"Accept": "application/json"}
    if dados is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    pedido = Request(
        url,
        data=json.dumps(dados).encode() if dados is not None else None,
        headers=headers,
        method=metodo,
    )
    try:
        with urlopen(pedido, timeout=90) as resposta:
            codigo = resposta.status
            corpo = resposta.read()
            request_id = resposta.headers.get("X-Request-ID")
    except HTTPError as erro:
        codigo = erro.code
        corpo = erro.read()
        request_id = erro.headers.get("X-Request-ID")

    try:
        resultado = json.loads(corpo)
    except json.JSONDecodeError:
        raise RuntimeError(f"Resposta não JSON: HTTP {codigo}") from None

    return codigo, resultado, request_id


def emitir_token(papel=None):
    adicionais = (
        {"tenant_id": "empresa-b", "papel": papel}
        if papel is not None else None
    )
    custom = auth.create_custom_token(
        usuario.uid, developer_claims=adicionais
    ).decode()

    codigo, resposta, _ = chamar(
        "POST",
        "https://identitytoolkit.googleapis.com/v1/"
        f"accounts:signInWithCustomToken?key={api_key}",
        {"token": custom, "returnSecureToken": True},
    )
    if codigo != 200 or "idToken" not in resposta:
        mensagem = resposta.get("error", {}).get("message", "")
        raise RuntimeError(
            f"Firebase recusou a autenticação: HTTP {codigo}; {mensagem}"
        )

    token = resposta["idToken"]
    trecho = token.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(
        trecho + "=" * (-len(trecho) % 4)
    ))
    assert claims.get("aud") == PROJETO
    assert claims.get("sub") == usuario.uid
    assert claims.get("tenant_id") == "empresa-b"
    assert claims.get("papel") == (papel or "funcionario")
    return token


try:
    token_valido = emitir_token()
    codigo, acesso, request_id = chamar(
        "GET", API + "/v1/onboarding/acesso", token=token_valido
    )
    assert codigo == 200, f"Controle válido retornou HTTP {codigo}."
    assert acesso.get("tenant_id") == "empresa-b"
    assert acesso.get("papel") == "funcionario"
    print(f"Controle válido: HTTP 200 | requestId={request_id}")

    token_recusado = emitir_token(PAPEL_TESTE)
    for rota in (
        "/v1/onboarding/acesso",
        "/v1/unidades",
        "/v1/consumos",
    ):
        codigo, resposta, request_id = chamar(
            "GET", API + rota, token=token_recusado
        )
        detalhe = resposta.get("detail", "")
        print(
            f"{rota}: HTTP {codigo} | {detalhe} | "
            f"requestId={request_id}"
        )
        assert codigo == 403, f"{rota}: esperado 403, recebido {codigo}."
        assert "Papel sem permissao" in detalhe

finally:
    atuais = auth.get_user(usuario.uid).custom_claims or {}
    assert atuais == originais, (
        "As permissões permanentes mudaram durante o teste. "
        "Confira a conta no Firebase antes de continuar."
    )
    print("Permissões permanentes da conta B preservadas.")

print("TESTE DE PAPEL NÃO PERMITIDO APROVADO.")
