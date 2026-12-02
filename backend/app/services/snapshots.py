"""Snapshots: agregados imutaveis, gravados num momento explicito.

Quando o agregado e produzido (CA-03)
-------------------------------------
Numa chamada de escrita, `POST /v1/snapshots`, e so nela. Leitura nunca
grava -- o criterio pede isso em letra, e a razao e pratica: um GET que
grava torna o custo do Firestore imprevisivel e faz duas telas abertas
disputarem o mesmo documento.

A alternativa seria recalcular a cada leitura, que e o que o
`/v1/consolidado` do CP2 faz. Com uma rede de 30 lojas e 12 meses isso
sao milhares de documentos lidos por abertura de dashboard, e a conta de
leitura do Spark acaba antes do mes.

Como o reenvio evita duplicar (CA-03)
-------------------------------------
Cada snapshot carrega a impressao digital do seu conteudo. Gerar de novo
a mesma competencia sem nada ter mudado devolve o snapshot que ja
existe, com 200 e `criado: false` -- nao cria versao nova. Se algum
lancamento mudou, a impressao muda e nasce a versao seguinte; a anterior
fica. Snapshot nunca e editado nem apagado: e o que torna o historico
auditavel e atende "preservar snapshots anteriores" do CA-04.
"""

from __future__ import annotations

import hashlib

from app.db import colecao_do_tenant
from app.dominio.agregacao import Agregado, CadastroUnidade, Lancamento, agregar
from app.dominio.numeros import como_texto, para_decimal
from app.dominio.regioes import regiao_da_uf
from app.dominio.revisoes import ATIVO
from app.services.autoria import agora

COLECAO = "snapshots"
SUBCOLECAO_UNIDADES = "unidades"
SUBCOLECAO_ITENS = "itens"

# Status de fator que obriga aviso no dashboard e nos relatorios.
FATOR_PRELIMINAR = "preliminar"


def id_da_linha(posicao: int) -> str:
    """Id da linha por unidade: a posicao, com zeros para ordenar como texto."""
    return f"{posicao:04d}"


def id_do_snapshot(competencia: str, versao: int) -> str:
    """Identificador legivel e ordenavel.

    Zeros a esquerda porque a paginacao ordena por id como texto: sem
    eles, "v10" viria antes de "v2" e a "ultima versao" seria a errada.
    """
    return f"{competencia}_v{versao:03d}"


def impressao_digital(agregado: Agregado, itens: list[dict] = ()) -> str:
    """Resume o conteudo do agregado em 16 hex.

    Cobre o que define o snapshot: total, cada unidade (com a situacao
    da coleta), cada regiao e cada escopo. Dois agregados com a mesma
    impressao sao o mesmo numero publicado -- e e isso que permite
    recusar uma versao nova sem conteudo novo.

    A situacao da coleta entra porque muda o que o snapshot diz mesmo
    sem mudar nenhum numero: declarar uma fonte esperada nova torna uma
    loja "parcial" e a tira da mediana. Sem isso, gerar de novo
    devolveria o snapshot antigo com a comparacao antiga.

    Os itens entram por (lancamento, revisao, status): uma correcao que
    nao muda o total -- trocar 1 MWh por 1000 kWh, por exemplo -- ainda
    assim muda o que a exportacao mostra, e tem de virar versao nova.
    """
    partes = [f"total={como_texto(agregado.total_kg_co2e)}"]
    partes += [
        f"i:{i['consumo_id']}:{i['revisao']}:{i['status']}"
        for i in sorted(itens, key=lambda i: i["consumo_id"])
    ]
    partes += [
        f"u:{u.unidade_id}={como_texto(u.emissao_kg_co2e)}:{u.fontes_lancadas}"
        f":{u.codigo or ''}:{int(u.unidade_ativa)}:{','.join(u.pendencias)}"
        f":{','.join(u.fontes_esperadas)}"
        for u in agregado.por_unidade
    ]
    partes += [
        f"r:{r.regiao}={como_texto(r.emissao_kg_co2e)}" for r in agregado.por_regiao
    ]
    partes += [
        f"e:{e.escopo}={como_texto(e.emissao_kg_co2e)}" for e in agregado.por_escopo
    ]
    return hashlib.sha256("|".join(partes).encode("utf-8")).hexdigest()[:16]


def _cadastro_de(doc_id: str, dados: dict) -> CadastroUnidade:
    return CadastroUnidade(
        unidade_id=doc_id,
        codigo=dados.get("codigo"),
        nome=dados.get("nome") or doc_id,
        # Macrorregiao do IBGE (CA-04 da #48). Unidade sem UF ou com UF
        # desconhecida nao some do total: cai em "--", visivel na tela
        # como cadastro a corrigir.
        regiao=regiao_da_uf(dados.get("uf")),
        ativa=True if dados.get("ativa") is None else bool(dados["ativa"]),
        fontes_esperadas=tuple(dados.get("fontes_esperadas") or ()),
    )


def _item_de(doc_id: str, dados: dict, ficha: CadastroUnidade | None) -> dict:
    """Um lancamento como estava no momento da geracao.

    E o que a exportacao (J5) le: tudo o que e preciso para refazer a
    conta de cabeca -- quantidade, conversao, fator, versao -- sem
    voltar ao lancamento, que pode ter sido corrigido depois.
    """
    from app.services.fatores import buscar_fator

    fator = buscar_fator(dados["fator_versao"], dados["fonte_id"])
    return {
        "consumo_id": doc_id,
        "unidade_id": dados["unidade_id"],
        "codigo": ficha.codigo if ficha else None,
        "unidade_nome": ficha.nome if ficha else dados["unidade_id"],
        "regiao": ficha.regiao if ficha else regiao_da_uf(None),
        "fonte_id": dados["fonte_id"],
        "escopo": dados["escopo"],
        "revisao": dados.get("revisao_atual") or 1,
        "status": dados.get("status") or ATIVO,
        "quantidade_informada": dados["quantidade_informada"],
        "unidade_informada": dados["unidade_informada"],
        "quantidade_convertida": dados["quantidade_convertida"],
        "unidade_base": dados["unidade_base"],
        "fator_versao": dados["fator_versao"],
        "fator_valor": dados["fator_valor"],
        "fator_status": fator.status if fator else None,
        "fator_referencia": fator.fonte_referencia if fator else None,
        "emissao_kg_co2e": dados["emissao_kg_co2e"],
        "criado_por_uid": dados.get("criado_por_uid"),
        "criado_em": dados.get("criado_em"),
        "atualizado_por_uid": dados.get("atualizado_por_uid"),
        "atualizado_em": dados.get("atualizado_em"),
    }


def ler_competencia(
    tenant_id: str, competencia: str
) -> tuple[list[Lancamento], list[CadastroUnidade], list[dict]]:
    """Le os consumos do mes e o cadastro das unidades.

    Esta e a leitura cara, e por isso acontece aqui -- uma vez, na
    geracao -- e nao a cada abertura do dashboard. O cadastro vem
    inteiro porque a loja que nao lancou nada tambem tem de aparecer.
    """
    from google.cloud.firestore_v1.base_query import FieldFilter

    cadastro = {
        doc.id: _cadastro_de(doc.id, doc.to_dict())
        for doc in colecao_do_tenant(tenant_id, "unidades").stream()
    }

    consumos = (
        colecao_do_tenant(tenant_id, "consumos")
        .where(filter=FieldFilter("competencia", "==", competencia))
        .stream()
    )

    lancamentos = []
    itens = []
    for doc in consumos:
        dados = doc.to_dict()
        ficha = cadastro.get(dados["unidade_id"])
        itens.append(_item_de(doc.id, dados, ficha))
        lancamentos.append(
            Lancamento(
                unidade_id=dados["unidade_id"],
                unidade_nome=ficha.nome if ficha else dados["unidade_id"],
                regiao=ficha.regiao if ficha else regiao_da_uf(None),
                fonte_id=dados["fonte_id"],
                escopo=dados["escopo"],
                emissao_kg_co2e=para_decimal(
                    dados["emissao_kg_co2e"], campo="emissao_kg_co2e"
                ),
                unidade_ativa=ficha.ativa if ficha else True,
                # Lancamento anterior ao CP4 nao tem status: era ativo.
                status=dados.get("status") or ATIVO,
                codigo=ficha.codigo if ficha else None,
            )
        )
    return lancamentos, list(cadastro.values()), itens


def linha_elegivel(linha: dict) -> bool:
    """Elegibilidade para a mediana, lida do que o snapshot gravou.

    Snapshot do CP4 grava `coleta_completa` e a regra e a do CA-06:
    ativa e com todas as fontes esperadas lancadas. Snapshot anterior
    nao tem o campo; para ele vale a regra com que foi publicado (ativa
    e com alguma fonte lancada) -- reler um relatorio antigo nao pode
    mudar o ranking que ele mostrou.
    """
    if not linha["unidade_ativa"]:
        return False
    if "coleta_completa" in linha:
        return bool(linha["coleta_completa"])
    return linha["fontes_lancadas"] > 0


def ultimo_snapshot(tenant_id: str, competencia: str):
    """O snapshot vigente da competencia: a maior versao gravada.

    Devolve (doc_id, dados) ou (None, None). Le so os snapshots daquele
    mes, que sao poucos -- nao a colecao inteira.
    """
    from google.cloud.firestore_v1.base_query import FieldFilter

    docs = list(
        colecao_do_tenant(tenant_id, COLECAO)
        .where(filter=FieldFilter("competencia", "==", competencia))
        .stream()
    )
    if not docs:
        return None, None

    ultimo = max(docs, key=lambda d: d.to_dict().get("versao", 0))
    return ultimo.id, ultimo.to_dict()


def _empresa(tenant_id: str) -> dict:
    """Codigo e nome da empresa, congelados no snapshot para os relatorios."""
    from app.services.empresas import buscar

    dados = buscar(tenant_id) or {}
    return {"codigo": tenant_id, "nome": dados.get("nome")}


def gravar(
    tenant_id: str,
    agregado: Agregado,
    *,
    uid: str,
    itens: list[dict] = (),
) -> tuple[str, dict, bool]:
    """Grava uma versao nova, ou devolve a existente se nada mudou.

    Retorna (id, documento, criado). `criado=False` significa reenvio
    sem mudanca: a resposta e 200 e nenhuma versao nasceu.
    """
    impressao = impressao_digital(agregado, itens)
    id_anterior, anterior = ultimo_snapshot(tenant_id, agregado.competencia)

    if anterior is not None and anterior.get("impressao_digital") == impressao:
        return id_anterior, anterior, False

    versao = (anterior.get("versao", 0) + 1) if anterior else 1
    snapshot_id = id_do_snapshot(agregado.competencia, versao)

    documento = {
        "competencia": agregado.competencia,
        "versao": versao,
        "gerado_em": agora(),
        "gerado_por_uid": uid,
        "impressao_digital": impressao,
        "total_kg_co2e": como_texto(agregado.total_kg_co2e),
        "unidades_no_total": len(agregado.por_unidade),
        # Resumos que o dashboard (#55) usa sem precisar paginar as linhas.
        "unidades_pendentes": sum(
            1 for u in agregado.por_unidade if u.unidade_ativa and u.pendencias
        ),
        "regioes_disponiveis": sorted({u.regiao for u in agregado.por_unidade}),
        "empresa": _empresa(tenant_id),
        # So dos itens que contam: um cancelado com fator preliminar nao
        # torna preliminar um numero que nao o usa.
        "versoes_de_fator": sorted(
            {i["fator_versao"] for i in itens if i["status"] == ATIVO}
        ),
        "tem_fator_preliminar": any(
            i["fator_status"] == FATOR_PRELIMINAR for i in itens if i["status"] == ATIVO
        ),
        "por_regiao": [
            {
                "regiao": r.regiao,
                "emissao_kg_co2e": como_texto(r.emissao_kg_co2e),
                "unidades": r.unidades,
            }
            for r in agregado.por_regiao
        ],
        "por_escopo": [
            {"escopo": e.escopo, "emissao_kg_co2e": como_texto(e.emissao_kg_co2e)}
            for e in agregado.por_escopo
        ],
    }

    colecao = colecao_do_tenant(tenant_id, COLECAO)
    colecao.document(snapshot_id).set(documento)

    # As linhas por unidade vao em subcolecao, e nao dentro do documento:
    # e o que permite pagina-las (CA-07) sem carregar a rede inteira, e
    # mantem o documento do snapshot pequeno e barato de ler.
    linhas = colecao.document(snapshot_id).collection(SUBCOLECAO_UNIDADES)

    # Posicao gravada junto de cada linha, e tambem como id do documento:
    # a paginacao por cursor ordena pelo id, e com id = posicao a primeira
    # pagina e o topo do ranking. Com o id da unidade (como ate o CP3), a
    # pagina 1 de uma rede de 30 lojas trazia 20 lojas em ordem de id, e
    # nao as 20 maiores. `por_unidade` ja vem ordenada do dominio.
    #
    # Loja sem nenhum lancamento aparece (com pendencias), mas sem
    # posicao no ranking: o dominio ja a poe no fim da lista, e o id do
    # documento continua sequencial para a paginacao.
    posicao = 0
    for ordem, u in enumerate(agregado.por_unidade, start=1):
        if u.fontes_lancadas > 0:
            posicao += 1
        linhas.document(id_da_linha(ordem)).set(
            {
                "unidade_id": u.unidade_id,
                "codigo": u.codigo,
                "unidade_nome": u.unidade_nome,
                "regiao": u.regiao,
                "emissao_kg_co2e": como_texto(u.emissao_kg_co2e),
                "fontes_lancadas": u.fontes_lancadas,
                "unidade_ativa": u.unidade_ativa,
                # Situacao da coleta congelada no snapshot: a comparacao
                # le daqui, e nao do cadastro de hoje, para que o ranking
                # publicado nao mude quando alguem edita a unidade.
                "pendencias": list(u.pendencias),
                "parcial": u.parcial,
                "coleta_completa": u.coleta_completa,
                # Nomes usados pelo dashboard desde o #55.
                "fontes_esperadas": list(u.fontes_esperadas),
                "fontes_faltantes": list(u.pendencias) if u.unidade_ativa else [],
                "posicao": posicao if u.fontes_lancadas > 0 else None,
            }
        )

    # Itens: cada lancamento como estava, para a exportacao sair do
    # snapshot e nao do dado vivo. Cancelados entram, marcados: o
    # auditor ve o que deixou de contar; os totais ja os excluiram.
    detalhes = colecao.document(snapshot_id).collection(SUBCOLECAO_ITENS)
    for item in itens:
        detalhes.document(item["consumo_id"]).set(item)

    return snapshot_id, documento, True


def gerar(tenant_id: str, competencia: str, *, uid: str):
    """Le, agrega e grava. O caminho completo da geracao."""
    lancamentos, cadastro, itens = ler_competencia(tenant_id, competencia)
    agregado = agregar(lancamentos, competencia, cadastro)
    return gravar(tenant_id, agregado, uid=uid, itens=itens)

