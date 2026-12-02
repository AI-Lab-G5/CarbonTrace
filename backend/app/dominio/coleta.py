"""Situacao da coleta de uma unidade no mes -- CA-04 da #48.

So e possivel calcular isto a partir do CP4, quando a unidade passou a
declarar `fontes_esperadas`. Antes disso, uma loja sem lancamento de
diesel podia estar devendo o diesel ou simplesmente nao ter gerador --
e nao havia como distinguir "nao lancou" de "nao tinha o que lancar".

Tres respostas, a partir de duas listas:

- `pendencias`: fontes esperadas sem lancamento ativo no mes;
- `parcial`: lancou alguma coisa, mas ainda falta fonte;
- `coleta_completa`: tem fontes esperadas e nenhuma pendente.

Unidade sem fontes esperadas declaradas nao e completa nem parcial: a
expectativa e desconhecida, e afirmar qualquer coisa seria inventar.
E por isso que ela tambem fica fora da mediana do CA-06.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class SituacaoColeta:
    pendencias: tuple[str, ...]
    parcial: bool
    coleta_completa: bool


def situacao_da_coleta(
    esperadas: Iterable[str], lancadas: Iterable[str]
) -> SituacaoColeta:
    """Compara o que a unidade deveria lancar com o que lancou.

    `lancadas` deve conter so fontes com lancamento ATIVO: um lancamento
    cancelado nao conta como coleta feita, e a fonte volta a ser
    pendencia -- e o que o CA-04 pede ao excluir cancelados.

    Fonte lancada fora das esperadas nao gera pendencia nem atrapalha a
    completude: pode acontecer quando o cadastro muda depois do
    lancamento, e o historico nao deve virar erro por isso.
    """
    conjunto_esperadas = set(esperadas)
    conjunto_lancadas = set(lancadas)

    pendencias = tuple(sorted(conjunto_esperadas - conjunto_lancadas))
    lancou_esperada = bool(conjunto_esperadas & conjunto_lancadas)

    return SituacaoColeta(
        pendencias=pendencias,
        parcial=lancou_esperada and bool(pendencias),
        coleta_completa=bool(conjunto_esperadas) and not pendencias,
    )
