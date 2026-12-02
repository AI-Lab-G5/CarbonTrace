"""Cliente do Firestore.

Quando FIRESTORE_EMULATOR_HOST esta definido, a biblioteca do Google
conecta no emulador automaticamente e nao exige credencial nenhuma.
E por isso que o desenvolvimento local nao gasta cota nem precisa de
chave de conta de servico.
"""

from functools import lru_cache

from google.cloud import firestore

from app.config import settings


@lru_cache(maxsize=1)
def get_db() -> firestore.Client:
    """Devolve o cliente do Firestore, criado uma unica vez."""
    return firestore.Client(project=settings.project_id)


def colecao_do_tenant(tenant_id: str, nome: str):
    """Caminho de uma colecao dentro do escopo de um tenant.

    Todo dado de cliente mora sob /tenants/{tenantId}/. Nenhuma consulta
    da aplicacao le a raiz de uma colecao global de dados de cliente --
    e esse o alicerce do isolamento entre empresas.
    """
    return get_db().collection("tenants").document(tenant_id).collection(nome)


def colecao_global(nome: str):
    """Colecao global, compartilhada e somente leitura para os tenants.

    Hoje so os fatores de emissao, que sao publicos e versionados.
    """
    return get_db().collection(nome)


def em_transacao(funcao):
    """Executa `funcao(transacao)` atomicamente e devolve o que ela devolver.

    Dentro da funcao, leia com `ref.get(transaction=transacao)` e grave
    com `transacao.set(ref, dados)` ou `transacao.create(ref, dados)`.
    Toda leitura vem antes de toda escrita: e exigencia do Firestore.

    O Firestore usa controle otimista: se outro processo alterar um
    documento lido no meio do caminho, a transacao e repetida do zero,
    com os dados novos. E isso que faz a conferencia de `revisao_base`
    ser confiavel -- a decisao "a revisao ainda e a mesma?" e tomada
    dentro da transacao, sobre o valor que de fato vai ser substituido.

    O desvio para `executar_transacao` existe so para o duble de testes,
    que nao implementa o decorador do SDK.
    """
    cliente = get_db()
    executar = getattr(cliente, "executar_transacao", None)
    if executar is not None:
        return executar(funcao)

    @firestore.transactional
    def _rodar(transacao):
        return funcao(transacao)

    return _rodar(cliente.transaction())
