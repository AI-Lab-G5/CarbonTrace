"""Exportacao de um snapshot -- J5 da #48 (CA-05).

Tudo sai do snapshot
--------------------
O relatorio e lido do snapshot gravado -- documento, linhas por unidade
e itens -- e nunca do dado vivo. E o que garante que o CSV de janeiro
exportado em junho, depois de uma correcao, diga o mesmo que o dashboard
de janeiro disse: o snapshot e imutavel, o lancamento nao.

Determinismo
------------
Exportar duas vezes o mesmo snapshot produz o mesmo arquivo, byte a
byte, a menos de `exportado_em`. Por isso toda ordem e explicita
(posicao no ranking, regiao, escopo, codigo + fonte + id) e nenhum
numero e reformatado: sai o texto gravado, o mesmo que a API devolve.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from app.db import colecao_do_tenant
from app.services.snapshots import COLECAO, SUBCOLECAO_ITENS, SUBCOLECAO_UNIDADES


@dataclass(frozen=True)
class Relatorio:
    """O que um relatorio precisa, lido de uma vez do snapshot."""

    snapshot_id: str
    snapshot: dict
    unidades: list[dict]
    itens: list[dict]


def carregar(tenant_id: str, snapshot_id: str) -> Relatorio | None:
    """Le o snapshot inteiro, sob o caminho do tenant. None se nao existe."""
    referencia = colecao_do_tenant(tenant_id, COLECAO).document(snapshot_id)
    documento = referencia.get()
    if not documento.exists:
        return None

    unidades = sorted(
        (d.to_dict() for d in referencia.collection(SUBCOLECAO_UNIDADES).stream()),
        # Sem posicao (loja sem lancamento) vai para o fim, como no
        # dominio; snapshot anterior ao CP4 sempre tem posicao.
        key=lambda u: (u["posicao"] is None, u["posicao"] or 0, u.get("codigo") or ""),
    )
    itens = sorted(
        (d.to_dict() for d in referencia.collection(SUBCOLECAO_ITENS).stream()),
        key=lambda i: (i.get("codigo") or i["unidade_id"], i["fonte_id"], i["consumo_id"]),
    )
    return Relatorio(snapshot_id, documento.to_dict(), unidades, itens)


def nome_do_arquivo(relatorio: Relatorio, extensao: str) -> str:
    snap = relatorio.snapshot
    return f"carbontrace_{snap['competencia']}_v{snap['versao']:03d}.{extensao}"


# --------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------

COLUNAS_CSV = (
    "secao",
    "snapshot_id",
    "competencia",
    "versao",
    "empresa",
    "regiao",
    "escopo",
    "codigo_unidade",
    "unidade_nome",
    "unidade_ativa",
    "posicao",
    "fontes_lancadas",
    "pendencias",
    "coleta_completa",
    "consumo_id",
    "fonte_id",
    "revisao",
    "status",
    "quantidade_informada",
    "unidade_informada",
    "quantidade_convertida",
    "unidade_base",
    "fator_versao",
    "fator_valor",
    "fator_status",
    "emissao_kg_co2e",
    "unidades",
    "impressao_digital",
    "gerado_em",
    "gerado_por_uid",
    "lancado_por_uid",
    "lancado_em",
    "alterado_por_uid",
    "alterado_em",
    "tem_fator_preliminar",
    "exportado_em",
)


def _sim_nao(valor: bool | None) -> str:
    if valor is None:
        return ""
    return "sim" if valor else "nao"


def linhas_csv(relatorio: Relatorio, *, exportado_em: str) -> list[dict]:
    """As linhas do CSV, na ordem em que saem.

    Separadas da escrita para que o teste confira conteudo sem depender
    de aspas e quebras de linha.
    """
    snap = relatorio.snapshot
    comum = {
        "snapshot_id": relatorio.snapshot_id,
        "competencia": snap["competencia"],
        "versao": snap["versao"],
    }

    linhas = [
        {
            **comum,
            "secao": "snapshot",
            "empresa": (snap.get("empresa") or {}).get("nome") or "",
            "emissao_kg_co2e": snap["total_kg_co2e"],
            "unidades": snap["unidades_no_total"],
            "impressao_digital": snap["impressao_digital"],
            "gerado_em": snap["gerado_em"],
            "gerado_por_uid": snap["gerado_por_uid"],
            "fator_versao": " ".join(snap.get("versoes_de_fator") or []),
            "tem_fator_preliminar": _sim_nao(snap.get("tem_fator_preliminar", False)),
            "exportado_em": exportado_em,
        }
    ]
    linhas += [
        {
            **comum,
            "secao": "regiao",
            "regiao": r["regiao"],
            "emissao_kg_co2e": r["emissao_kg_co2e"],
            "unidades": r["unidades"],
        }
        for r in sorted(snap.get("por_regiao", []), key=lambda r: r["regiao"])
    ]
    linhas += [
        {
            **comum,
            "secao": "escopo",
            "escopo": e["escopo"],
            "emissao_kg_co2e": e["emissao_kg_co2e"],
        }
        for e in sorted(snap.get("por_escopo", []), key=lambda e: e["escopo"])
    ]
    linhas += [
        {
            **comum,
            "secao": "unidade",
            "regiao": u["regiao"],
            "codigo_unidade": u.get("codigo") or "",
            "unidade_nome": u["unidade_nome"],
            "unidade_ativa": _sim_nao(u["unidade_ativa"]),
            "posicao": "" if u["posicao"] is None else u["posicao"],
            "fontes_lancadas": u["fontes_lancadas"],
            "pendencias": " ".join(u.get("pendencias") or []),
            "coleta_completa": _sim_nao(u.get("coleta_completa")),
            "emissao_kg_co2e": u["emissao_kg_co2e"],
        }
        for u in relatorio.unidades
    ]
    linhas += [
        {
            **comum,
            "secao": "item",
            "regiao": i["regiao"],
            "escopo": i["escopo"],
            "codigo_unidade": i.get("codigo") or "",
            "unidade_nome": i["unidade_nome"],
            "consumo_id": i["consumo_id"],
            "fonte_id": i["fonte_id"],
            "revisao": i["revisao"],
            "status": i["status"],
            "quantidade_informada": i["quantidade_informada"],
            "unidade_informada": i["unidade_informada"],
            "quantidade_convertida": i["quantidade_convertida"],
            "unidade_base": i["unidade_base"],
            "fator_versao": i["fator_versao"],
            "fator_valor": i["fator_valor"],
            "fator_status": i.get("fator_status") or "",
            "emissao_kg_co2e": i["emissao_kg_co2e"],
            # Autoria do lancamento (CA-05): quem lancou e quem fez a
            # ultima alteracao (correcao ou cancelamento), com as datas.
            "lancado_por_uid": i.get("criado_por_uid") or "",
            "lancado_em": i.get("criado_em") or "",
            "alterado_por_uid": i.get("atualizado_por_uid") or "",
            "alterado_em": i.get("atualizado_em") or "",
        }
        for i in relatorio.itens
    ]
    return linhas


def gerar_csv(relatorio: Relatorio, *, exportado_em: str) -> str:
    """CSV RFC 4180: virgula, ponto decimal, CRLF, UTF-8.

    Ponto decimal e nao virgula porque os numeros saem exatamente como
    a API os devolve; quem abre no Excel em portugues importa por
    "Dados > De Texto/CSV" escolhendo o ponto como separador decimal.
    """
    saida = io.StringIO()
    escritor = csv.DictWriter(
        saida, fieldnames=COLUNAS_CSV, restval="", lineterminator="\r\n"
    )
    escritor.writeheader()
    escritor.writerows(linhas_csv(relatorio, exportado_em=exportado_em))
    return saida.getvalue()
