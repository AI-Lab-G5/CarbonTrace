"""Tipos de backup e permissoes precisam preservar dados sem expo-los."""

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "backup", Path(__file__).with_name("backup_firestore.py")
)
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


def test_roundtrip_values():
    from google.cloud.firestore import GeoPoint

    data = {
        "null": None,
        "bool": True,
        "large": 2**62,
        "bytes": b"\x00\xff",
        "time": datetime(2026, 1, 1, tzinfo=timezone.utc),
        "geo": GeoPoint(-15, -47),
        "array": [1, "dois", {"type": "timestamp", "value": "campo do usuario"}],
    }
    assert backup.decode(backup.encode(data)) == data


def test_unknown_type_fails():
    with pytest.raises(TypeError):
        backup.encode(object())


def test_backup_is_private_and_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.setattr(
        backup,
        "document_records",
        lambda db: iter([{"path": "tenants/a", "data": backup.encode({"nome": "QA"})}]),
    )
    output = tmp_path / "backup.json"
    count, digest = backup.backup(None, output, "demo-carbontrace")
    assert count == 1 and len(digest) == 64
    assert output.stat().st_mode & 0o777 == 0o600
    assert json.loads(output.read_text())["document_count"] == 1
    with pytest.raises(FileExistsError):
        backup.backup(None, output, "demo-carbontrace")


def test_failed_backup_does_not_leave_incomplete_file(tmp_path, monkeypatch):
    def broken(db):
        raise RuntimeError("interrompido")
        yield

    monkeypatch.setattr(backup, "document_records", broken)
    output = tmp_path / "incompleto.json"
    with pytest.raises(RuntimeError):
        backup.backup(None, output, "demo-carbontrace")
    assert not output.exists()
