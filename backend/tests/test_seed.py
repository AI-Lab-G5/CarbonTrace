"""O seed nao sobrescreve versao de fatores ja publicada -- #48.

Lancamentos guardam a versao do fator com que foram calculados. Se o
seed regravasse "v2" com outro numero, o recalculo de todo lancamento
feito com "v2" passaria a dar outro resultado -- e ninguem saberia por
que. Fator corrigido e versao nova.
"""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from app.db import colecao_do_tenant, colecao_global

pytestmark = pytest.mark.precisa_banco

_CAMINHO = Path(__file__).resolve().parents[1] / "scripts" / "seed.py"
_spec = importlib.util.spec_from_file_location("seed", _CAMINHO)
seed = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seed)

PASTA_DADOS = Path(__file__).resolve().parents[2] / "docs" / "dados"


def _conjunto(arquivo="fatores-v2.json") -> dict:
    return json.loads((PASTA_DADOS / arquivo).read_text(encoding="utf-8"))


def _versao_nova(nome="v-seed") -> dict:
    conjunto = _conjunto()
    conjunto["versao"] = nome
    return conjunto


def test_versao_inexistente_e_criada():
    conjunto = _versao_nova()
    assert seed.publicar_versao(colecao_global("fatores"), conjunto) == "criada"
    gravado = colecao_global("fatores").document("v-seed").get().to_dict()
    assert gravado == seed.documento_da_versao(conjunto)


def test_versao_identica_e_pulada():
    conjunto = _versao_nova()
    seed.publicar_versao(colecao_global("fatores"), conjunto)
    assert seed.publicar_versao(colecao_global("fatores"), conjunto) == "identica"


def test_versao_com_conteudo_diferente_e_recusada_sem_gravar():
    original = _versao_nova()
    seed.publicar_versao(colecao_global("fatores"), original)

    alterado = copy.deepcopy(original)
    alterado["fatores"][0]["kg_co2e_por_unidade"] = "9.9999"
    with pytest.raises(seed.VersaoDivergente, match="v-seed"):
        seed.publicar_versao(colecao_global("fatores"), alterado)

    gravado = colecao_global("fatores").document("v-seed").get().to_dict()
    assert gravado == seed.documento_da_versao(original)


def test_seed_completo_roda_duas_vezes(monkeypatch, capsys):
    """O banco de teste ja tem v1 e v2 publicadas igual aos arquivos: o
    seed as pula, cria as unidades e, rodando de novo, nao duplica nada."""
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080")
    monkeypatch.setattr(seed, "_pasta_dados", lambda: PASTA_DADOS)

    assert seed.main() == 0
    assert "ja publicada" in capsys.readouterr().out

    unidades = [d.to_dict() for d in colecao_do_tenant("empresa-a", "unidades").stream()]
    assert sorted(u["codigo"] for u in unidades) == ["asa-norte", "goiania-cd", "taguatinga"]
    assert all(u["fontes_esperadas"] for u in unidades)

    # Codigo reservado no mesmo indice da API: criar outra com o mesmo da 409.
    indice = colecao_do_tenant("empresa-a", "indice_codigo_unidade").document("asa-norte")
    assert indice.get().exists

    assert seed.main() == 0
    assert len(list(colecao_do_tenant("empresa-a", "unidades").stream())) == 3


def test_seed_para_com_erro_se_o_arquivo_diverge_do_publicado(monkeypatch, capsys, banco):
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080")
    monkeypatch.setattr(seed, "_pasta_dados", lambda: PASTA_DADOS)
    publicado = colecao_global("fatores").document("v2").get().to_dict()
    publicado["status"] = "vigente"
    colecao_global("fatores").document("v2").set(publicado)

    assert seed.main() == 1
    assert "imutavel" in capsys.readouterr().out
    assert colecao_global("fatores").document("v2").get().to_dict()["status"] == "vigente"


def test_codigo_do_seed_bloqueia_duplicado_pela_api(monkeypatch, como_funcionario):
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080")
    monkeypatch.setattr(seed, "_pasta_dados", lambda: PASTA_DADOS)
    seed.main()

    resposta = como_funcionario.post(
        "/v1/unidades",
        json={"codigo": "asa-norte", "nome": "Outra", "cidade": "Brasilia", "uf": "DF"},
    )
    assert resposta.status_code == 409


def test_publicacao_concorrente_nao_e_sobrescrita():
    """Outro processo publica a mesma versao entre a leitura e a gravacao.

    A primeira leitura "nao ve" a versao (simulando a corrida); a gravacao
    tem de falhar por ja existir, e nao passar por cima do que o outro
    processo publicou.
    """
    colecao = colecao_global("fatores")
    concorrente = _versao_nova()
    concorrente["status"] = "vigente"
    colecao.document("v-seed").set(seed.documento_da_versao(concorrente))

    class _Ausente:
        exists = False

    class _RefAtrasada:
        def __init__(self, real):
            self._real = real
            self._leituras = 0

        def get(self):
            self._leituras += 1
            return _Ausente() if self._leituras == 1 else self._real.get()

        def create(self, dados):
            return self._real.create(dados)

        def set(self, dados):
            return self._real.set(dados)

    class _ColecaoAtrasada:
        def document(self, doc_id):
            return _RefAtrasada(colecao.document(doc_id))

    with pytest.raises(seed.VersaoDivergente):
        seed.publicar_versao(_ColecaoAtrasada(), _versao_nova())

    assert colecao.document("v-seed").get().to_dict()["status"] == "vigente"
