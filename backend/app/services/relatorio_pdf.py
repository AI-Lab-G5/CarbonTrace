"""Relatorio PDF de um snapshot -- J5 da #48 (CA-05).

Le o mesmo `Relatorio` que o CSV (`app.services.exportacao.carregar`):
os dois arquivos saem do snapshot gravado e mostram os mesmos numeros,
no mesmo texto que a API devolve. A comparacao com a mediana usa a mesma
regra de elegibilidade da rota (`linha_elegivel`), para que o PDF e o
dashboard nao discordem sobre quem esta fora da curva.

Por que fpdf2
-------------
Puro Python, sem dependencia de sistema (nada de wkhtmltopdf ou Cairo
na imagem do Cloud Run) e com tabela que quebra pagina sozinha. A fonte
e a Helvetica embutida no leitor de PDF, que so cobre Latin-1: acentos
do portugues passam, travessao e subscrito nao -- por isso o texto e
escrito em "CO2e" e "-", e qualquer caractere fora do Latin-1 vindo do
cadastro vira "?" em vez de derrubar a geracao.
"""

from __future__ import annotations

from datetime import datetime

from fpdf import FPDF
from fpdf.fonts import FontFace

from app.dominio.agregacao import TotalUnidade, comparar
from app.dominio.numeros import para_decimal
from app.services.exportacao import Relatorio
from app.services.snapshots import linha_elegivel

TITULO = "Inventario de emissoes - CarbonTrace"

AVISO_NAO_CERTIFICACAO = (
    "Este relatorio e gerado a partir dos dados informados pela propria "
    "empresa. Nao e certificacao, auditoria nem verificacao por terceira "
    "parte, e nao substitui um inventario verificado segundo o GHG Protocol "
    "ou norma equivalente."
)

AVISO_VAZIO = (
    "Nenhum lancamento valido nesta competencia: o snapshot foi gerado sem "
    "dados e todos os totais sao zero. Se havia consumos a lancar, lance-os "
    "e gere um snapshot novo; este continua registrado como foi publicado."
)

AVISO_PRELIMINAR = (
    "ATENCAO: parte dos lancamentos usa fatores de emissao com status "
    "PRELIMINAR. O total pode mudar quando a versao definitiva dos fatores "
    "for publicada; um snapshot novo sera necessario nesse caso."
)

METODOLOGIA = (
    "Emissao de cada lancamento = quantidade convertida para a unidade base "
    "x fator de emissao da versao registrada no lancamento. Resultado em kg "
    "CO2e, arredondado a 3 casas decimais (meio-par, ROUND_HALF_EVEN) uma "
    "unica vez, no lancamento; totais sao somas sem novo arredondamento. "
    "Lancamentos cancelados nao entram em total nenhum e aparecem marcados "
    "na lista de itens. Regiao = macrorregiao do IBGE pela UF da unidade "
    "(\"--\" para UF ausente ou desconhecida). Comparacao: mediana das "
    "unidades ativas com coleta completa (todas as fontes esperadas "
    "lancadas), com no minimo 3 elegiveis; alerta quando o desvio absoluto "
    "passa de 50%."
)

_TROCAS = {
    "—": "-",
    "–": "-",
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
    "₂": "2",
    "…": "...",
}


def _texto(valor) -> str:
    """Texto seguro para a fonte Latin-1 embutida."""
    texto = "" if valor is None else str(valor)
    for de, para in _TROCAS.items():
        texto = texto.replace(de, para)
    return texto.encode("latin-1", "replace").decode("latin-1")


class _Documento(FPDF):
    def __init__(self, rodape: str) -> None:
        super().__init__(orientation="L", unit="mm", format="A4")
        self._rodape = rodape
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(12, 12, 12)

    def footer(self) -> None:
        self.set_y(-10)
        self.set_font("Helvetica", size=7)
        self.cell(0, 5, _texto(f"{self._rodape}  |  pagina {self.page_no()}/{{nb}}"), align="C")


def _titulo_de_secao(pdf: FPDF, texto: str) -> None:
    pdf.ln(3)
    pdf.set_font("Helvetica", style="B", size=11)
    pdf.cell(0, 7, _texto(texto), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)


def _paragrafo(pdf: FPDF, texto: str, *, negrito: bool = False) -> None:
    pdf.set_font("Helvetica", style="B" if negrito else "", size=8)
    pdf.multi_cell(0, 4.2, _texto(texto), align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=8)


def _tabela(pdf: FPDF, cabecalho: list[str], linhas: list[list], larguras: tuple) -> None:
    if not linhas:
        # Tabela so com cabecalho parece defeito; uma linha dizendo que
        # nao ha dados e o que o leitor precisa.
        _paragrafo(pdf, "(sem registros)")
        return
    pdf.set_font("Helvetica", size=7.5)
    with pdf.table(
        width=sum(larguras),
        align="LEFT",
        col_widths=larguras,
        headings_style=FontFace(emphasis="BOLD"),
        line_height=4.6,
        text_align="LEFT",
        first_row_as_headings=True,
    ) as tabela:
        for linha in [cabecalho, *linhas]:
            celulas = tabela.row()
            for valor in linha:
                celulas.cell(_texto(valor))
    pdf.set_font("Helvetica", size=8)


def _autoria(uid: str | None, quando: str | None) -> str:
    """'uid AAAA-MM-DD HH:MM' -- a data completa esta no CSV."""
    if not uid:
        return "-"
    return f"{uid} {(quando or '')[:16].replace('T', ' ')}".strip()


def _comparacao(relatorio: Relatorio):
    elegiveis = [
        TotalUnidade(
            unidade_id=u["unidade_id"],
            unidade_nome=u["unidade_nome"],
            regiao=u["regiao"],
            emissao_kg_co2e=para_decimal(u["emissao_kg_co2e"], campo="emissao_kg_co2e"),
            fontes_lancadas=u["fontes_lancadas"],
            unidade_ativa=True,
            codigo=u.get("codigo"),
        )
        for u in relatorio.unidades
        if linha_elegivel(u)
    ]
    return comparar(elegiveis)


def gerar_pdf(relatorio: Relatorio, *, exportado_em: str) -> bytes:
    snap = relatorio.snapshot
    empresa = (snap.get("empresa") or {}).get("nome") or (snap.get("empresa") or {}).get(
        "codigo", ""
    )
    rotulo = f"{relatorio.snapshot_id}  |  impressao {snap['impressao_digital']}"

    pdf = _Documento(rodape=rotulo)
    # Metadados fixos pelo snapshot, e nao pela hora da exportacao: o
    # que muda entre duas exportacoes fica so no texto `exportado_em`.
    pdf.set_creation_date(datetime.fromisoformat(snap["gerado_em"]))
    pdf.set_title(_texto(f"{TITULO} - {snap['competencia']}"))
    pdf.set_creator("CarbonTrace")
    pdf.add_page()

    # ---- cabecalho ----
    pdf.set_font("Helvetica", style="B", size=15)
    pdf.cell(0, 9, _texto(TITULO), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=9)
    for rotulo_campo, valor in (
        ("Empresa", empresa),
        ("Competencia", snap["competencia"]),
        ("Snapshot", f"{relatorio.snapshot_id} (versao {snap['versao']})"),
        ("Gerado em", f"{snap['gerado_em']} por {snap['gerado_por_uid']}"),
        ("Impressao digital", snap["impressao_digital"]),
        ("Versoes de fator", ", ".join(snap.get("versoes_de_fator") or []) or "-"),
        ("Exportado em", exportado_em),
    ):
        pdf.cell(38, 5, _texto(f"{rotulo_campo}:"))
        pdf.cell(0, 5, _texto(valor), new_x="LMARGIN", new_y="NEXT")

    if not relatorio.itens or not any(i["status"] == "ativo" for i in relatorio.itens):
        pdf.ln(2)
        _paragrafo(pdf, AVISO_VAZIO, negrito=True)

    if snap.get("tem_fator_preliminar"):
        pdf.ln(2)
        _paragrafo(pdf, AVISO_PRELIMINAR, negrito=True)

    # ---- totais ----
    _titulo_de_secao(pdf, f"Total da competencia: {snap['total_kg_co2e']} kg CO2e")
    _tabela(
        pdf,
        ["Regiao", "Unidades", "Emissao (kg CO2e)"],
        [
            [r["regiao"], r["unidades"], r["emissao_kg_co2e"]]
            for r in sorted(snap.get("por_regiao", []), key=lambda r: r["regiao"])
        ],
        (60, 30, 50),
    )
    pdf.ln(2)
    _tabela(
        pdf,
        ["Escopo", "Emissao (kg CO2e)"],
        [
            [f"Escopo {e['escopo']}", e["emissao_kg_co2e"]]
            for e in sorted(snap.get("por_escopo", []), key=lambda e: e["escopo"])
        ],
        (60, 50),
    )

    # ---- unidades ----
    _titulo_de_secao(pdf, "Unidades (ordem do ranking)")
    _tabela(
        pdf,
        ["#", "Codigo", "Unidade", "Regiao", "Ativa", "Emissao (kg CO2e)", "Coleta", "Pendencias"],
        [
            [
                "-" if u["posicao"] is None else u["posicao"],
                u.get("codigo") or "",
                u["unidade_nome"],
                u["regiao"],
                "sim" if u["unidade_ativa"] else "nao",
                u["emissao_kg_co2e"],
                "completa" if u.get("coleta_completa") else (
                    "parcial" if u.get("parcial") else "pendente"
                ),
                ", ".join(u.get("pendencias") or []) or "-",
            ]
            for u in relatorio.unidades
        ],
        (10, 30, 62, 28, 14, 34, 22, 73),
    )

    # ---- comparacao ----
    comparacao = _comparacao(relatorio)
    _titulo_de_secao(pdf, "Comparacao com a mediana")
    if not comparacao.disponivel:
        _paragrafo(pdf, f"Indisponivel: {comparacao.motivo}")
    else:
        _paragrafo(pdf, f"Mediana: {comparacao.mediana_kg_co2e} kg CO2e")
        _tabela(
            pdf,
            ["Codigo", "Unidade", "Emissao (kg CO2e)", "Desvio (%)", "Alerta"],
            [
                [
                    linha.codigo or "",
                    linha.unidade_nome,
                    linha.emissao_kg_co2e,
                    linha.desvio_percentual,
                    "ALERTA" if linha.alerta else "-",
                ]
                for linha in comparacao.linhas
            ],
            (30, 80, 40, 30, 25),
        )

    # ---- itens ----
    _titulo_de_secao(pdf, "Lancamentos")
    _tabela(
        pdf,
        [
            "Codigo",
            "Fonte",
            "Rev.",
            "Status",
            "Qtd. informada",
            "Qtd. convertida",
            "Fator",
            "Versao",
            "Emissao (kg CO2e)",
            "Lancado por / em",
            "Alterado por / em",
        ],
        [
            [
                i.get("codigo") or i["unidade_id"],
                i["fonte_id"],
                i["revisao"],
                i["status"],
                f"{i['quantidade_informada']} {i['unidade_informada']}",
                f"{i['quantidade_convertida']} {i['unidade_base']}",
                i["fator_valor"],
                f"{i['fator_versao']} ({i.get('fator_status') or '-'})",
                i["emissao_kg_co2e"],
                _autoria(i.get("criado_por_uid"), i.get("criado_em")),
                _autoria(i.get("atualizado_por_uid"), i.get("atualizado_em")),
            ]
            for i in relatorio.itens
        ],
        (24, 22, 10, 18, 28, 30, 16, 30, 27, 34, 34),
    )

    # ---- metodologia e aviso ----
    _titulo_de_secao(pdf, "Metodologia")
    _paragrafo(pdf, METODOLOGIA)
    referencias = sorted(
        {i["fator_referencia"] for i in relatorio.itens if i.get("fator_referencia")}
    )
    if referencias:
        _paragrafo(pdf, "Referencias dos fatores: " + "; ".join(referencias))

    _titulo_de_secao(pdf, "Aviso")
    _paragrafo(pdf, AVISO_NAO_CERTIFICACAO)

    return bytes(pdf.output())
