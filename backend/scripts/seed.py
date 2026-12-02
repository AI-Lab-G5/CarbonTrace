"""Carrega o catalogo de fatores e dados de exemplo no emulador.

Uso (com o emulador no ar):

    FIRESTORE_EMULATOR_HOST=127.0.0.1:8080 python scripts/seed.py

Nao roda contra a nuvem por engano: sem FIRESTORE_EMULATOR_HOST o script
recusa. Gravar dado de teste em producao e o tipo de acidente que ninguem
percebe na hora.

Publicar versao de fatores e operacao administrativa, feita por aqui --
nao ha tela nem rota para isso, e o CA-01 dispensa de proposito.

Versao publicada nao e sobrescrita
----------------------------------
Rodar o seed de novo e seguro: versao que ja existe com o mesmo conteudo
e pulada. Versao que ja existe com conteudo DIFERENTE faz o seed parar
com erro, sem gravar nada por cima. Lancamentos guardam a versao do
fator com que foram calculados; mudar o conteudo de "v2" depois disso
faria o recalculo desses lancamentos dar outro numero. Fator corrigido
e versao nova, com outro nome.
"""

import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

VERSOES = ["fatores-v1.json", "fatores-v2.json"]

# Com codigo e fontes esperadas, como o cadastro exige desde o CP4: sem
# eles a unidade nao tem desempate de ranking e nunca entra na mediana.
UNIDADES_EXEMPLO = [
    {
        "codigo": "asa-norte",
        "nome": "Loja Asa Norte",
        "cidade": "Brasilia",
        "uf": "DF",
        "ativa": True,
        "fontes_esperadas": ["eletricidade"],
    },
    {
        "codigo": "taguatinga",
        "nome": "Loja Taguatinga",
        "cidade": "Taguatinga",
        "uf": "DF",
        "ativa": True,
        "fontes_esperadas": ["eletricidade"],
    },
    {
        "codigo": "goiania-cd",
        "nome": "Centro de Distribuicao",
        "cidade": "Goiania",
        "uf": "GO",
        "ativa": True,
        "fontes_esperadas": ["eletricidade", "diesel"],
    },
]


class VersaoDivergente(Exception):
    """A versao ja publicada tem conteudo diferente do arquivo."""

    def __init__(self, versao: str) -> None:
        self.versao = versao
        super().__init__(
            f"A versao {versao} ja esta publicada com conteudo diferente do "
            "arquivo. Versao publicada e imutavel: publique o fator corrigido "
            "como versao nova (outro nome), em vez de alterar esta."
        )


def documento_da_versao(conjunto: dict) -> dict:
    return {
        "vigencia_inicio": conjunto["vigencia_inicio"],
        "vigencia_fim": conjunto.get("vigencia_fim"),
        "publicado_em": conjunto["publicado_em"],
        "status": conjunto["status"],
        "fatores": conjunto["fatores"],
    }


def publicar_versao(colecao_fatores, conjunto: dict) -> str:
    """Publica a versao se ela nao existe. Devolve "criada" ou "identica".

    Levanta `VersaoDivergente` se ja existe com outro conteudo. A criacao
    usa `create()`, que falha se outro processo publicou no meio do
    caminho -- e nesse caso a versao e conferida de novo.
    """
    from google.api_core.exceptions import AlreadyExists

    versao = conjunto["versao"]
    documento = documento_da_versao(conjunto)
    referencia = colecao_fatores.document(versao)

    existente = referencia.get()
    if not existente.exists:
        try:
            referencia.create(documento)
            return "criada"
        except AlreadyExists:
            existente = referencia.get()

    if existente.to_dict() != documento:
        raise VersaoDivergente(versao)
    return "identica"


def _pasta_dados() -> Path:
    """Localiza docs/dados.

    No container o backend e a raiz e docs/ esta montada em /docs; fora
    dele, docs/ fica um nivel acima. Procurar nos dois evita um caminho
    que so funciona em um dos ambientes.
    """
    candidatos = [
        Path("/docs/dados"),
        BACKEND.parent / "docs" / "dados",
        BACKEND / "docs" / "dados",
    ]
    for caminho in candidatos:
        if caminho.is_dir():
            return caminho
    raise FileNotFoundError(
        "Pasta docs/dados nao encontrada. Procurei em:\n  "
        + "\n  ".join(str(c) for c in candidatos)
    )


def main() -> int:
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        print("ERRO: defina FIRESTORE_EMULATOR_HOST antes de rodar o seed.")
        print("Este script nunca deve gravar na nuvem.")
        return 1

    os.environ.setdefault("FIREBASE_PROJECT_ID", "demo-carbontrace")

    from app.db import colecao_do_tenant, colecao_global
    from app.services.codigos import reservar

    pasta = _pasta_dados()

    for arquivo in VERSOES:
        conjunto = json.loads((pasta / arquivo).read_text(encoding="utf-8"))
        versao = conjunto["versao"]
        try:
            resultado = publicar_versao(colecao_global("fatores"), conjunto)
        except VersaoDivergente as erro:
            print(f"ERRO: {erro}")
            return 1
        if resultado == "identica":
            print(f"Fatores {versao}: ja publicada, identica ao arquivo. Pulada.")
            continue
        fontes = ", ".join(f["fonte_id"] for f in conjunto["fatores"])
        print(f"Fatores {versao} (vigencia {conjunto['vigencia_inicio']}): {fontes}")

    # Duas empresas de proposito: com uma so, o isolamento entre tenants
    # nunca seria exercitado em desenvolvimento.
    for tenant in ("empresa-a", "empresa-b"):
        existentes = list(colecao_do_tenant(tenant, "unidades").limit(1).stream())
        if existentes:
            print(f"{tenant}: ja tem unidades, nada a fazer.")
            continue
        for unidade in UNIDADES_EXEMPLO:
            referencia = colecao_do_tenant(tenant, "unidades").document()
            # Mesmo indice que POST /v1/unidades usa: sem a reserva, a API
            # aceitaria outra unidade com o mesmo codigo depois do seed.
            reservar(tenant, unidade["codigo"], referencia.id)
            referencia.set(unidade)
        print(f"{tenant}: {len(UNIDADES_EXEMPLO)} unidades criadas.")

    print("\nSeed concluido.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
