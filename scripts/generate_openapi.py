import yaml
from pathlib import Path

from app.main import app

spec = app.openapi()

# 1. servers — resolve no-empty-servers
spec["servers"] = [
    {"url": "http://localhost:8000", "description": "Desenvolvimento local"},
    {"url": "https://carbontrace-api-tyn2.onrender.com", "description": "Produção (Render)"},
]

# 2. license — resolve o warning info-license
spec["info"]["license"] = {"name": "Proprietary"}

# 3. esquema de autenticação (Firebase ID token enviado como Bearer)
spec.setdefault("components", {}).setdefault("securitySchemes", {})["bearerAuth"] = {
    "type": "http",
    "scheme": "bearer",
    "bearerFormat": "JWT",
    "description": "Firebase ID token obtido no login do frontend.",
}

# 4. security na raiz — operações protegidas herdam, resolvendo security-defined
spec["security"] = [{"bearerAuth": []}]

# 5. /healthz e /readyz são públicas: sobrescrevem a herança com lista vazia
ROTAS_PUBLICAS = {"/healthz", "/readyz"}
for rota_publica in ROTAS_PUBLICAS:
    if rota_publica in spec["paths"] and "get" in spec["paths"][rota_publica]:
        spec["paths"][rota_publica]["get"]["security"] = []

# 6. 4XX documentados — opcional, elimina o warning operation-4xx-response
for path, item in spec["paths"].items():
    for method, operation in item.items():
        if method not in {"get", "post", "put", "patch", "delete"}:
            continue
        if path in ROTAS_PUBLICAS:
            continue
        responses = operation.setdefault("responses", {})
        responses.setdefault("401", {"description": "Token ausente, inválido ou expirado"})
        responses.setdefault("403", {"description": "Usuário sem acesso ao tenant solicitado"})

# 7. grava (mantendo o cabeçalho de aviso)
cabecalho = "# Nao editar a mao -- o contrato segue a implementacao.\n\n"
Path("docs/api/openapi.yaml").write_text(
    cabecalho + yaml.safe_dump(spec, sort_keys=False, allow_unicode=True),
    encoding="utf-8",
)
