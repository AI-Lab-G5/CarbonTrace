"""Exportacao PDF de um snapshot -- J5 da #48 (CA-05).

O PDF e lido de volta com o pypdf e conferido pelo texto: o que importa
e que os numeros e os avisos estejam la, nao a posicao de cada celula.
"""

import io
from datetime import UTC

import pytest
from pypdf import PdfReader

from app.services.relatorio_pdf import AVISO_NAO_CERTIFICACAO, AVISO_PRELIMINAR
from tests.conftest import publicar_versao_de_teste

pytestmark = pytest.mark.precisa_banco

MES = "2026-01"


def _unidade(cliente, codigo, uf, nome=None):
    resposta = cliente.post(
        "/v1/unidades",
        json={
            "codigo": codigo,
            "nome": nome or f"Loja {codigo}",
            "cidade": "Cidade",
            "uf": uf,
            "fontes_esperadas": ["eletricidade"],
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()["id"]


def _lancar(cliente, unidade_id, quantidade, competencia=MES):
    resposta = cliente.post(
        "/v1/consumos",
        json={
            "unidade_id": unidade_id,
            "competencia": competencia,
            "fonte_id": "eletricidade",
            "quantidade": quantidade,
            "unidade_medida": "kWh",
        },
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def _gerar(cliente, competencia=MES):
    return cliente.post("/v1/snapshots", json={"competencia": competencia}).json()["snapshot"]


def _texto(resposta) -> str:
    leitor = PdfReader(io.BytesIO(resposta.content))
    return "\n".join(pagina.extract_text() for pagina in leitor.pages)


def _sem_quebras(texto: str) -> str:
    """O pypdf quebra linha onde o PDF quebrou; para procurar frases, junta."""
    return " ".join(texto.split())


@pytest.fixture
def snapshot(como_funcionario):
    a = _unidade(como_funcionario, "loja-a", "SP")
    b = _unidade(como_funcionario, "loja-b", "PR")
    _lancar(como_funcionario, a, "1500")
    _lancar(como_funcionario, b, "1000")
    return _gerar(como_funcionario)


def _exportar(cliente, snapshot_id):
    return cliente.get(f"/v1/snapshots/{snapshot_id}/exportar.pdf")


def test_responde_pdf_como_anexo(como_funcionario, snapshot):
    resposta = _exportar(como_funcionario, snapshot["id"])
    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "application/pdf"
    assert resposta.content.startswith(b"%PDF")
    assert (
        resposta.headers["content-disposition"]
        == 'attachment; filename="carbontrace_2026-01_v001.pdf"'
    )


def test_traz_os_numeros_do_snapshot(como_funcionario, snapshot):
    texto = _texto(_exportar(como_funcionario, snapshot["id"]))
    assert "Total da competencia: 106.500 kg CO2e" in texto
    assert "63.900" in texto  # loja-a
    assert "42.600" in texto  # loja-b
    assert "Sudeste" in texto and "Sul" in texto
    assert snapshot["impressao_digital"] in texto
    assert "0.0426" in texto


def test_traz_metodologia_e_aviso_de_nao_certificacao(como_funcionario, snapshot):
    texto = _sem_quebras(_texto(_exportar(como_funcionario, snapshot["id"])))
    assert "Metodologia" in texto
    assert "ROUND_HALF_EVEN" in texto
    assert _sem_quebras(AVISO_NAO_CERTIFICACAO) in texto


def test_avisa_fator_preliminar(como_funcionario, snapshot):
    texto = _sem_quebras(_texto(_exportar(como_funcionario, snapshot["id"])))
    assert _sem_quebras(AVISO_PRELIMINAR) in texto


def test_sem_fator_preliminar_nao_avisa(como_funcionario, banco):
    publicar_versao_de_teste(banco, "v-teste", vigencia_inicio="2026-06")
    unidade = _unidade(como_funcionario, "loja-a", "SP")
    _lancar(como_funcionario, unidade, "1500", competencia="2026-06")
    snap = _gerar(como_funcionario, "2026-06")

    texto = _sem_quebras(_texto(_exportar(como_funcionario, snap["id"])))
    assert "PRELIMINAR" not in texto
    assert _sem_quebras(AVISO_NAO_CERTIFICACAO) in texto


def test_reexportar_muda_so_exportado_em(como_funcionario, snapshot):
    def sem_exportado_em(texto):
        return [linha for linha in texto.splitlines() if not linha.startswith("Exportado em")]

    primeira = _texto(_exportar(como_funcionario, snapshot["id"]))
    segunda = _texto(_exportar(como_funcionario, snapshot["id"]))
    assert sem_exportado_em(primeira) == sem_exportado_em(segunda)


def test_nome_fora_do_latin1_nao_derruba_a_geracao(como_funcionario):
    unidade = _unidade(como_funcionario, "loja-a", "SP", nome="Loja São João — Centro \U0001f600")
    _lancar(como_funcionario, unidade, "1500")
    snap = _gerar(como_funcionario)

    resposta = _exportar(como_funcionario, snap["id"])
    assert resposta.status_code == 200
    assert "Loja São João - Centro ?" in _texto(resposta)


def test_muitos_lancamentos_quebram_pagina(como_funcionario):
    for indice in range(45):
        unidade = _unidade(como_funcionario, f"loja-{indice:02d}", "SP")
        _lancar(como_funcionario, unidade, "1000")
    snap = _gerar(como_funcionario)

    leitor = PdfReader(io.BytesIO(_exportar(como_funcionario, snap["id"]).content))
    assert len(leitor.pages) > 1
    texto = "\n".join(pagina.extract_text() for pagina in leitor.pages)
    assert all(f"loja-{indice:02d}" in texto for indice in range(45))


def test_snapshot_inexistente_e_404(como_funcionario):
    assert _exportar(como_funcionario, "2026-01_v999").status_code == 404


def test_outra_empresa_nao_exporta(como_funcionario, como_outra_empresa, snapshot):
    assert _exportar(como_outra_empresa, snapshot["id"]).status_code == 404


def test_data_de_criacao_do_pdf_e_a_do_snapshot(como_funcionario, snapshot):
    """Metadado fixo pelo snapshot: exportar de novo nao muda o arquivo
    alem do texto `exportado_em`."""
    from datetime import datetime

    from app.db import colecao_do_tenant
    from tests.conftest import TENANT_A

    # Data do snapshot bem longe de agora: sem isso, snapshot e
    # exportacao caem no mesmo segundo e o teste passa mesmo se o PDF
    # usar a hora da exportacao.
    ref = colecao_do_tenant(TENANT_A, "snapshots").document(snapshot["id"])
    ref.set({**ref.get().to_dict(), "gerado_em": "2026-02-01T09:30:00+00:00"})

    leitor = PdfReader(io.BytesIO(_exportar(como_funcionario, snapshot["id"]).content))
    assert leitor.metadata.creation_date == datetime(2026, 2, 1, 9, 30, tzinfo=UTC)


def test_mediana_do_pdf_usa_a_mesma_regra_do_dashboard(como_funcionario):
    """Tres lojas completas (42,600 / 85,200 / 127,800) e uma pendente.
    A pendente fica fora: mediana 85,200, a mesma da rota /comparacao.
    Se entrasse com zero, a mediana cairia para 63,900."""
    for codigo, quantidade in (("loja-a", "1000"), ("loja-b", "2000"), ("loja-c", "3000")):
        _lancar(como_funcionario, _unidade(como_funcionario, codigo, "SP"), quantidade)
    _unidade(como_funcionario, "loja-pendente", "SP")
    snap = _gerar(como_funcionario)

    dashboard = como_funcionario.get(f"/v1/snapshots/{snap['id']}/comparacao").json()
    assert dashboard["mediana_kg_co2e"] == "85.200"

    texto = _texto(_exportar(como_funcionario, snap["id"]))
    assert "Mediana: 85.200 kg CO2e" in texto


def test_pdf_mostra_autoria_dos_lancamentos(como_funcionario, como_colega):
    unidade = _unidade(como_funcionario, "loja-a", "SP")
    consumo = _lancar(como_funcionario, unidade, "1500")
    como_colega.post(
        f"/v1/consumos/{consumo['id']}/corrigir",
        json={
            "quantidade": "1000",
            "unidade_medida": "kWh",
            "motivo": "leitura errada",
            "revisao_base": 1,
        },
    )
    snap = _gerar(como_funcionario)

    texto = _texto(_exportar(como_funcionario, snap["id"]))
    assert "Lancado por / em" in texto
    assert "ana " in texto
    assert "carlos " in texto


def test_snapshot_vazio_gera_pdf_explicativo(como_funcionario):
    """CA-05: snapshot sem lancamento sai com explicacao, nao com tabelas vazias."""
    from app.services.relatorio_pdf import AVISO_VAZIO

    snap = _gerar(como_funcionario)
    resposta = _exportar(como_funcionario, snap["id"])
    assert resposta.status_code == 200

    texto = _sem_quebras(_texto(resposta))
    assert _sem_quebras(AVISO_VAZIO) in texto
    assert "(sem registros)" in texto
    assert "Total da competencia: 0.000 kg CO2e" in texto


def test_competencia_so_com_cancelado_tambem_explica(como_funcionario):
    from app.services.relatorio_pdf import AVISO_VAZIO

    unidade = _unidade(como_funcionario, "loja-a", "SP")
    consumo = _lancar(como_funcionario, unidade, "1500")
    como_funcionario.post(
        f"/v1/consumos/{consumo['id']}/cancelar",
        json={"motivo": "duplicado", "revisao_base": 1},
    )
    snap = _gerar(como_funcionario)

    texto = _sem_quebras(_texto(_exportar(como_funcionario, snap["id"])))
    assert _sem_quebras(AVISO_VAZIO) in texto


def test_com_lancamento_valido_nao_mostra_aviso_de_vazio(como_funcionario, snapshot):
    from app.services.relatorio_pdf import AVISO_VAZIO

    texto = _sem_quebras(_texto(_exportar(como_funcionario, snapshot["id"])))
    assert _sem_quebras(AVISO_VAZIO) not in texto
