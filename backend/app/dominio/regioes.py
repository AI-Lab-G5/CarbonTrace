"""Macrorregioes do IBGE a partir da UF -- CA-04 da #48.

Ate o CP3 a "regiao" do dashboard era a propria UF, como provisorio
registrado no ADR-010. O contrato do CP4 fixa a definicao: as cinco
grandes regioes do IBGE. E o recorte que relatorios de emissao no Brasil
usam, e o unico que permite comparar a rede com dados publicos
regionais.

A tabela e fixa e esta no codigo, e nao num cadastro: a divisao regional
do IBGE nao muda com frequencia, e uma tabela editavel seria um jeito de
um erro de digitacao mudar o total de uma regiao sem ninguem perceber.

UF desconhecida cai em `--`, e nao some do total: uma loja com UF
digitada errado aparece no dashboard como cadastro a corrigir, em vez de
desaparecer da soma regional.
"""

from __future__ import annotations

SEM_REGIAO = "--"

NORTE = "Norte"
NORDESTE = "Nordeste"
CENTRO_OESTE = "Centro-Oeste"
SUDESTE = "Sudeste"
SUL = "Sul"

REGIOES = (NORTE, NORDESTE, CENTRO_OESTE, SUDESTE, SUL)

_REGIAO_DA_UF: dict[str, str] = {
    "AC": NORTE, "AM": NORTE, "AP": NORTE, "PA": NORTE,
    "RO": NORTE, "RR": NORTE, "TO": NORTE,
    "AL": NORDESTE, "BA": NORDESTE, "CE": NORDESTE, "MA": NORDESTE,
    "PB": NORDESTE, "PE": NORDESTE, "PI": NORDESTE, "RN": NORDESTE,
    "SE": NORDESTE,
    "DF": CENTRO_OESTE, "GO": CENTRO_OESTE, "MS": CENTRO_OESTE,
    "MT": CENTRO_OESTE,
    "ES": SUDESTE, "MG": SUDESTE, "RJ": SUDESTE, "SP": SUDESTE,
    "PR": SUL, "RS": SUL, "SC": SUL,
}  # fmt: skip


def regiao_da_uf(uf: str | None) -> str:
    """Macrorregiao do IBGE, ou `--` para UF ausente ou desconhecida."""
    if not uf:
        return SEM_REGIAO
    return _REGIAO_DA_UF.get(uf.strip().upper(), SEM_REGIAO)


def regiao_do_filtro(texto: str | None) -> str:
    """Traduz o que veio no `?regiao=` para o nome gravado no snapshot.

    Aceita o nome da regiao em qualquer caixa ("sudeste", "Centro-Oeste")
    e, para quem ainda manda UF como no CP3, a UF ("SP" -> "Sudeste").
    O que nao for nenhum dos dois volta como veio, e o filtro devolve
    pagina vazia -- e nao um erro, como qualquer outro filtro sem
    resultado.
    """
    limpo = (texto or "").strip()
    if not limpo:
        return ""
    for nome in (*REGIOES, SEM_REGIAO):
        if limpo.casefold() == nome.casefold():
            return nome
    da_uf = regiao_da_uf(limpo)
    return da_uf if da_uf != SEM_REGIAO else limpo
