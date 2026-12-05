"""Gate de cobertura por linhas; recusa relatorios vazios ou sem dominio."""

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path


def domain_coverage(path: Path) -> tuple[int, int]:
    root = ET.parse(path).getroot()
    covered = total = files = 0
    for item in root.findall(".//class"):
        filename = item.get("filename", "").replace("\\", "/").removeprefix("app/")
        if not filename.startswith("dominio/"):
            continue
        files += 1
        for line in item.findall("./lines/line"):
            total += 1
            covered += int(line.get("hits", "0")) > 0
    if not files or not total:
        raise ValueError(
            "Relatorio sem linhas de app/dominio; cobertura nao comprovada."
        )
    return covered, total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--minimum", type=float, default=80)
    args = parser.parse_args()
    if not 0 <= args.minimum <= 100:
        parser.error("minimum deve estar entre 0 e 100")
    try:
        covered, total = domain_coverage(args.xml)
    except (OSError, ET.ParseError, ValueError) as error:
        parser.exit(1, f"Cobertura nao verificada: {error}\n")
    percent = covered / total * 100
    print(
        f"Dominio: {covered}/{total} linhas = {percent:.2f}% (minimo {args.minimum:.2f}%)"
    )
    return 0 if percent >= args.minimum else 1


if __name__ == "__main__":
    raise SystemExit(main())
