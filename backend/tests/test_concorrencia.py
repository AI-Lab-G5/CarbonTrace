"""Correcoes simultaneas sobre a mesma revisao -- CA-06 da #48.

Varias pessoas abrem o mesmo lancamento (revisao 1) e enviam uma
correcao ao mesmo tempo. Exatamente uma tem de vencer; todas as outras
recebem 409, e o historico fica com duas revisoes -- nunca com uma
correcao apagando a outra em silencio.

Como o teste forca a intercalacao
---------------------------------
O defeito classico aqui e ler a revisao atual FORA da transacao,
conferir, e so depois gravar. Entre a leitura e a gravacao cabe outra
requisicao, e as duas passam. Para que esse defeito nao dependa de
sorte para aparecer, o teste faz cada leitura de fora de transacao
esperar 50 ms DEPOIS de ler: todas as threads seguram "revisao 1" na
mao enquanto a primeira grava. Se o codigo decidir com essa leitura,
mais de uma passa.

A primeira versao esperava ANTES de ler, e o mutante sobrevivia: a
thread que acordava primeiro lia e gravava em menos de um milissegundo,
e as outras ja liam o valor novo. A janela que importa e a entre ler e
gravar, nao a anterior a leitura.

Com o codigo correto, a leitura que decide acontece dentro da
transacao, sob o trinco, e a lentidao nao muda nada.
"""

import threading
import time
from decimal import Decimal

import pytest

from tests.conftest import _cliente_como
from tests.duble_firestore import _DocumentRef

pytestmark = pytest.mark.precisa_banco

UNIDADE = {"codigo": "asa-norte", "nome": "Loja Asa Norte", "cidade": "Brasilia", "uf": "DF"}
CONCORRENTES = 8


@pytest.fixture
def leitura_fora_de_transacao_lenta(monkeypatch):
    original = _DocumentRef.get

    def get_lento(self, transaction=None):
        lido = original(self, transaction=transaction)
        if transaction is None:
            # Depois de ler, nao antes: o que importa e alargar a janela
            # entre a leitura e a gravacao. Com a pausa antes da leitura,
            # a primeira thread a acordar lia e gravava em menos de um
            # milissegundo, e as outras ja liam o valor novo -- o teste
            # passava com o defeito presente.
            time.sleep(0.05)
        return lido

    monkeypatch.setattr(_DocumentRef, "get", get_lento)


@pytest.fixture
def consumo(como_funcionario):
    unidade = como_funcionario.post("/v1/unidades", json=UNIDADE).json()["id"]
    return como_funcionario.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade,
            "competencia": "2026-01",
            "fonte_id": "eletricidade",
            "quantidade": "1500",
            "unidade_medida": "kWh",
        },
    ).json()


def _corrigir_em_paralelo(consumo_id: str) -> list[tuple[int, dict]]:
    """Dispara CONCORRENTES correcoes sobre a revisao 1, todas juntas."""
    largada = threading.Barrier(CONCORRENTES)
    resultados: list[tuple[int, dict]] = []
    trava = threading.Lock()

    def tentar(indice: int) -> None:
        # Cada thread com seu cliente e sua quantidade: se duas vencessem,
        # daria para saber quais. Alterna entre duas pessoas da empresa.
        persona = "funcionario-a" if indice % 2 == 0 else "colega-a"
        with _cliente_como(persona) as cliente:
            largada.wait()
            resposta = cliente.post(
                f"/v1/consumos/{consumo_id}/corrigir",
                json={
                    "quantidade": str(1000 + indice),
                    "unidade_medida": "kWh",
                    "motivo": f"correcao {indice}",
                    "revisao_base": 1,
                },
            )
        with trava:
            resultados.append((resposta.status_code, resposta.json()))

    threads = [threading.Thread(target=tentar, args=(i,)) for i in range(CONCORRENTES)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert len(resultados) == CONCORRENTES, "alguma thread nao terminou"
    return resultados


def test_exatamente_uma_correcao_vence(
    como_funcionario, consumo, leitura_fora_de_transacao_lenta
):
    resultados = _corrigir_em_paralelo(consumo["id"])

    vencedoras = [corpo for codigo, corpo in resultados if codigo == 200]
    recusadas = [codigo for codigo, _ in resultados if codigo == 409]

    assert len(vencedoras) == 1, f"{len(vencedoras)} correcoes venceram sobre a mesma base"
    assert len(recusadas) == CONCORRENTES - 1


def test_historico_fica_com_duas_revisoes(
    como_funcionario, consumo, leitura_fora_de_transacao_lenta
):
    _corrigir_em_paralelo(consumo["id"])

    historico = como_funcionario.get(f"/v1/consumos/{consumo['id']}/revisoes").json()
    assert [r["revisao"] for r in historico["itens"]] == [1, 2]


def test_lancamento_gravado_e_o_da_vencedora(
    como_funcionario, consumo, leitura_fora_de_transacao_lenta
):
    """O documento atual e a revisao 2 tem de contar a mesma historia."""
    resultados = _corrigir_em_paralelo(consumo["id"])
    vencedora = next(corpo for codigo, corpo in resultados if codigo == 200)

    atual = como_funcionario.get(f"/v1/consumos/{consumo['id']}").json()
    assert atual["revisao_atual"] == 2
    assert atual["emissao_kg_co2e"] == vencedora["emissao_kg_co2e"]

    revisao_2 = como_funcionario.get(
        f"/v1/consumos/{consumo['id']}/revisoes"
    ).json()["itens"][1]
    assert revisao_2["emissao_kg_co2e"] == vencedora["emissao_kg_co2e"]


def test_agregado_final_bate_com_o_gravado(
    como_funcionario, consumo, leitura_fora_de_transacao_lenta
):
    """O CA-06 pede isto em letra: o total do snapshot e o da vencedora."""
    resultados = _corrigir_em_paralelo(consumo["id"])
    vencedora = next(corpo for codigo, corpo in resultados if codigo == 200)

    snap = como_funcionario.post(
        "/v1/snapshots", json={"competencia": "2026-01"}
    ).json()["snapshot"]
    assert Decimal(snap["total_kg_co2e"]) == Decimal(vencedora["emissao_kg_co2e"])
