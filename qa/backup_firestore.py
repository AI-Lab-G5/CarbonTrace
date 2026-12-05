"""Backup Firestore somente leitura, privado e com tipos preservados.

Nao exporta Firebase Auth e nao e uma captura transacional do banco.
"""

import argparse
import base64
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path


def encode(value):
    from google.cloud.firestore import DocumentReference, GeoPoint

    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean", "value": value}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, float):
        return {
            "type": "double",
            "value": repr(value) if not math.isfinite(value) else value,
        }
    if isinstance(value, str):
        return {"type": "string", "value": value}
    if isinstance(value, bytes):
        return {"type": "bytes", "value": base64.b64encode(value).decode("ascii")}
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError(
                "Timestamp sem timezone nao pode ser exportado implicitamente."
            )
        formatted = (
            value.rfc3339()
            if hasattr(value, "rfc3339")
            else value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        )
        return {"type": "timestamp", "value": formatted}
    if isinstance(value, GeoPoint):
        return {
            "type": "geopoint",
            "latitude": value.latitude,
            "longitude": value.longitude,
        }
    if isinstance(value, DocumentReference):
        return {"type": "reference", "value": value._document_path}
    if isinstance(value, dict):
        return {
            "type": "map",
            "value": {key: encode(item) for key, item in value.items()},
        }
    if isinstance(value, (list, tuple)):
        return {"type": "array", "value": [encode(item) for item in value]}
    raise TypeError(f"Tipo Firestore nao suportado: {type(value).__name__}")


def decode(item, db=None):
    from google.api_core.datetime_helpers import DatetimeWithNanoseconds
    from google.cloud.firestore import GeoPoint

    kind = item["type"]
    if kind == "null":
        return None
    if kind in ("boolean", "string"):
        return item["value"]
    if kind == "integer":
        return int(item["value"])
    if kind == "double":
        return float(item["value"])
    if kind == "bytes":
        return base64.b64decode(item["value"], validate=True)
    if kind == "timestamp":
        return DatetimeWithNanoseconds.from_rfc3339(item["value"])
    if kind == "geopoint":
        return GeoPoint(item["latitude"], item["longitude"])
    if kind == "map":
        return {key: decode(value, db) for key, value in item["value"].items()}
    if kind == "array":
        return [decode(value, db) for value in item["value"]]
    if kind == "reference":
        prefix = (
            f"projects/{db.project}/databases/{db._database}/documents/" if db else ""
        )
        if not prefix or not item["value"].startswith(prefix):
            raise ValueError(
                "Referencia de outro projeto/database requer restauracao explicita."
            )
        return db.document(item["value"][len(prefix) :])
    raise ValueError(f"Tipo desconhecido: {kind}")


def document_records(db):
    def visit(collection):
        # list_documents tambem inclui pais ausentes com subcolecoes.
        for reference in collection.list_documents():
            snapshot = reference.get()
            if snapshot.exists:
                yield {"path": reference.path, "data": encode(snapshot.to_dict())}
            for child in reference.collections():
                yield from visit(child)

    for collection in db.collections():
        yield from visit(collection)


def backup(db, output: Path, project: str):
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    count = 0
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write('{"schema":"carbontrace-firestore-v1","project":')
            json.dump(project, stream)
            stream.write(',"started_at":')
            json.dump(datetime.now(timezone.utc).isoformat(), stream)
            stream.write(',"documents":[')
            for record in document_records(db):
                if count:
                    stream.write(",")
                json.dump(record, stream, ensure_ascii=False, allow_nan=False)
                count += 1
            stream.write('],"document_count":' + str(count) + "}\n")
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(f"Backup criado: {count} documentos; SHA256={digest}.")
    print("Arquivo privado: nao anexar ao Git, PR, issue ou artefatos publicos.")
    return count, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--confirm-project", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--allow-production-read", action="store_true")
    args = parser.parse_args()
    if args.project != args.confirm_project:
        parser.error("Confirme explicitamente o mesmo projeto.")
    emulator = os.environ.get("FIRESTORE_EMULATOR_HOST")
    if emulator:
        if args.project != "demo-carbontrace" or emulator.split(":")[0] not in (
            "127.0.0.1",
            "localhost",
            "firebase-emulator",
        ):
            parser.error("Emulador deve ser local e pertencer a demo-carbontrace.")
    elif not args.allow_production_read:
        parser.error(
            "Backup de nuvem requer --allow-production-read e credencial protegida."
        )
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore

    db = firestore.Client(
        project=args.project,
        **({"credentials": AnonymousCredentials()} if emulator else {}),
    )
    backup(db, args.output, args.project)


if __name__ == "__main__":
    main()
