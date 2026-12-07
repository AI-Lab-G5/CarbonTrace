"""Sonda somente leitura dos dois sites e da API, com verificacao de SHA."""

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len(args.sha) != 40 or any(c not in "0123456789abcdef" for c in args.sha):
        parser.error(
            "Informe o SHA completo para evitar comparar referencias mutaveis."
        )
    start = time.monotonic()
    records = []
    for base in ("https://carbontrace-g5.web.app", "https://carbontrace-c6fd6.web.app"):
        for suffix in ("/", "/version.json"):
            url = base + suffix + "?smoke=" + str(time.time_ns())
            with urlopen(
                Request(url, headers={"Cache-Control": "no-cache"}), timeout=90
            ) as response:
                body = response.read()
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status} em {base}{suffix}")
                if suffix == "/version.json" and json.loads(body)["sha"] != args.sha:
                    raise RuntimeError(f"SHA divergente em {base}")
                records.append({"endpoint": base + suffix, "http": response.status})
    base = "https://carbontrace-api-tyn2.onrender.com"
    for suffix in ("/healthz", "/readyz"):
        with urlopen(
            base + suffix + "?smoke=" + str(time.time_ns()), timeout=90
        ) as response:
            body = json.load(response)
            if response.status != 200:
                raise RuntimeError(f"HTTP {response.status} em {suffix}")
            if suffix == "/healthz":
                if body.get("commit") != args.sha or body.get("emulador") is not False:
                    raise RuntimeError("API fora do SHA/ambiente esperado.")
            elif body.get("status") != "pronto":
                raise RuntimeError("Firestore indisponivel.")
            records.append(
                {"endpoint": base + suffix, "http": response.status, "body": body}
            )
    result = {
        "at": datetime.now(timezone.utc).isoformat(),
        "sha": args.sha,
        "probe_duration_seconds": time.monotonic() - start,
        "results": records,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("Smoke aprovado nos dois sites e na API; resultado em", args.output)


if __name__ == "__main__":
    main()
