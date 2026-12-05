"""O gate precisa falhar com cobertura baixa, ausente ou XML invalido."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "coverage_gate", Path(__file__).with_name("check_coverage.py")
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def test_only_domain_lines_count(tmp_path):
    xml = tmp_path / "coverage.xml"
    xml.write_text("""<coverage><packages><package><classes>
    <class filename="app/dominio/calculo.py"><lines>
    <line number="1" hits="2"/><line number="2" hits="0"/>
    </lines></class><class filename="routers/saude.py"><lines>
    <line number="1" hits="100"/></lines></class>
    </classes></package></packages></coverage>""")
    assert gate.domain_coverage(xml) == (1, 2)


@pytest.mark.parametrize("filename", ["dominio/calculo.py", "app/dominio/calculo.py"])
def test_coverage_paths_from_pytest_cov(tmp_path, filename):
    xml = tmp_path / "coverage.xml"
    xml.write_text(
        f'<coverage><class filename="{filename}"><lines><line hits="1"/></lines></class></coverage>'
    )
    assert gate.domain_coverage(xml) == (1, 1)


def test_empty_report_does_not_pass(tmp_path):
    xml = tmp_path / "coverage.xml"
    xml.write_text("<coverage/>")
    with pytest.raises(ValueError):
        gate.domain_coverage(xml)


@pytest.mark.parametrize("hits,expected", [("0", 1), ("1", 0)])
def test_cli_enforces_threshold(tmp_path, hits, expected):
    import subprocess
    import sys

    xml = tmp_path / "coverage.xml"
    xml.write_text(
        f'<coverage><class filename="dominio/calculo.py"><lines><line hits="{hits}"/></lines></class></coverage>'
    )
    result = subprocess.run(
        [sys.executable, str(Path(gate.__file__)), str(xml), "--minimum", "80"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == expected
