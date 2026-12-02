"""Revisoes de um lancamento: correcao e cancelamento -- CA-03 da #48.

Um lancamento nunca e sobrescrito. Cada mudanca gera uma revisao nova,
numerada, imutavel; a anterior fica guardada. E o que permite responder,
dois anos depois, "qual era este numero no relatorio de marco, antes da
correcao?" -- pergunta que um sistema que sobrescreve nao consegue
responder.

Controle de concorrencia otimista
---------------------------------
Toda alteracao diz sobre qual revisao ela foi feita (`revisao_base`).
Se, entre a pessoa abrir a tela e enviar a correcao, outra pessoa ja
corrigiu, a revisao atual nao e mais a base -- e a segunda correcao e
recusada com 409, em vez de apagar a primeira sem ninguem perceber.

E "otimista" porque nao trava nada enquanto a pessoa edita: parte do
principio de que conflito e raro e so confere no momento de gravar.
A alternativa, travar o lancamento enquanto alguem o edita, deixaria
registros presos quando o navegador fecha no meio.

Este modulo decide; quem garante que a decisao e tomada sobre o valor
que de fato vai ser substituido e a transacao, em `app.db.em_transacao`.
"""

from __future__ import annotations

from app.dominio.erros import ErroDeDominio

ATIVO = "ativo"
CANCELADO = "cancelado"
STATUS_VALIDOS = (ATIVO, CANCELADO)

PRIMEIRA_REVISAO = 1


class MotivoObrigatorio(ErroDeDominio):
    """Correcao e cancelamento exigem justificativa.

    Num inventario auditavel, um numero que mudou sem motivo registrado
    e indistinguivel de um numero adulterado.
    """

    def mensagem(self) -> str:
        return "Informe o motivo da alteracao. Ele fica registrado na revisao."


class LancamentoCancelado(ErroDeDominio):
    """Lancamento cancelado nao volta, nem e corrigido."""

    def mensagem(self) -> str:
        return (
            "Este lancamento esta cancelado e nao aceita alteracao. "
            "O historico dele continua disponivel em /revisoes."
        )


class RevisaoDesatualizada(ErroDeDominio):
    """Outra pessoa alterou o lancamento depois que esta abriu a tela."""

    def __init__(self, revisao_atual: int, revisao_base: int) -> None:
        self.revisao_atual = revisao_atual
        self.revisao_base = revisao_base
        super().__init__(self.mensagem())

    def mensagem(self) -> str:
        return (
            f"O lancamento foi alterado enquanto voce editava: a revisao "
            f"atual e {self.revisao_atual}, e sua alteracao partiu da "
            f"{self.revisao_base}. Recarregue para ver a versao atual antes "
            "de alterar."
        )


def conferir_alteracao(
    *,
    status_atual: str,
    revisao_atual: int,
    revisao_base: int,
    motivo: str,
) -> int:
    """Confere se a alteracao pode ser feita e devolve o numero da nova revisao.

    A ordem das conferencias importa para a mensagem que o usuario ve:

    1. Motivo vazio e erro de quem preencheu -- nada mais adianta antes.
    2. Cancelado e definitivo -- dizer "recarregue" seria inutil.
    3. Revisao desatualizada e o caso que se resolve recarregando.
    """
    if not motivo or not motivo.strip():
        raise MotivoObrigatorio()

    if status_atual == CANCELADO:
        raise LancamentoCancelado()

    if revisao_base != revisao_atual:
        raise RevisaoDesatualizada(revisao_atual, revisao_base)

    return revisao_atual + 1
