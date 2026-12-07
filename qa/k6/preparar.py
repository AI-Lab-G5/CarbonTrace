"""Provisiona uma conta de carga somente em Auth/Firestore Emulators locais."""

import json
import os
import secrets
from pathlib import Path
from urllib.request import Request, urlopen
from uuid import uuid4


def main():
    project = os.environ.get("FIREBASE_PROJECT_ID")
    if project != "demo-carbontrace":
        raise SystemExit("FIREBASE_PROJECT_ID deve ser demo-carbontrace.")
    for name in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST"):
        host = os.environ.get(name, "").split(":")[0]
        if host not in ("localhost", "127.0.0.1", "firebase-emulator"):
            raise SystemExit(f"{name} deve apontar para emulador local.")
    import firebase_admin
    from firebase_admin import auth

    firebase_admin.initialize_app(options={"projectId": project})
    run = uuid4().hex[:10]
    tenant = f"qa-k6-{run}"
    email = f"{tenant}@example.test"
    password = secrets.token_urlsafe(24)
    user = auth.create_user(email=email, password=password, email_verified=True)
    auth.set_custom_user_claims(user.uid, {"tenant_id": tenant, "papel": "funcionario"})
    url = (
        "http://"
        + os.environ["FIREBASE_AUTH_EMULATOR_HOST"]
        + "/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=demo-carbontrace-key"
    )
    payload = json.dumps(
        {"email": email, "password": password, "returnSecureToken": True}
    )
    with urlopen(
        Request(
            url, data=payload.encode(), headers={"Content-Type": "application/json"}
        ),
        timeout=30,
    ) as response:
        token = json.load(response)["idToken"]
    output = Path("qa-results/k6-input.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(output, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        json.dump(
            {"project_id": project, "tenant_id": tenant, "run": run, "token": token},
            stream,
        )
    os.chmod(output, 0o600)
    print(f"Fixture sintetica criada em {output}; token nao exibido.")


if __name__ == "__main__":
    main()
