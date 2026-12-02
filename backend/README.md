# CarbonTrace - Backend

API de inventário de emissões de GEE. FastAPI + Cloud Firestore.

Versão **0.3.0** - Checkpoint 3, entrega das Jornadas 1 a 4, autoria e código único de empresa.

## Subir tudo

Pela raiz do repositório:

```bash
cp backend/.env.example backend/.env
docker compose -f infra/dev/docker-compose.yml up
```

| Serviço | URL |
|---|---|
| API | http://localhost:8000 |
| Documentação interativa | http://localhost:8000/docs |
| Emulator Suite | http://localhost:4000 |
| Frontend | http://localhost:3000 |

Com os containers no ar, carregue o catálogo de fatores e as unidades de
exemplo:

```bash
docker compose -f infra/dev/docker-compose.yml exec backend python scripts/seed.py
```

O seed publica **duas versões** de fatores (v1 vigente em 2025, v2 a partir de
2026-01) e cria `empresa-a` e `empresa-b`. As duas empresas existem de
propósito: com um tenant só, o isolamento nunca seria exercitado em
desenvolvimento.

## Autenticação

**Não há mais cabeçalho de debug.** Até o CP1 existia um `AUTH_MODE=emulator`
que aceitava `X-Debug-Uid` e `X-Debug-Tenant` sem assinatura. Foi removido:
uma porta de desenvolvimento que o deploy pode esquecer aberta é um risco
permanente, e não é preciso - o Auth Emulator emite ID token de verdade,
localmente.

Toda rota sob `/v1` exige:

```
Authorization: Bearer <id_token>
```

O token é verificado pelo SDK do Firebase. A identidade sai de duas custom
claims, **nunca** de algo enviado no corpo ou na query:

| Claim | Uso | Ausente ou inválida |
|---|---|---|
| `tenant_id` | define o caminho dos dados acessíveis | 403 |
| `papel` | precisa ser `funcionario` | 403 |

Sem token, 401. Token expirado, 401. O `tenant_id` vindo da claim é o que
monta o caminho `/tenants/{id}/...` - o isolamento vem da estrutura do
caminho, não de um filtro por campo que alguém possa esquecer de escrever.

Para obter um token no ambiente local, o front autentica contra o Auth
Emulator (`FIREBASE_AUTH_EMULATOR_HOST`); as claims são atribuídas pelo
DevOps na configuração do emulador (issue #13).

### Exceções públicas

`GET /healthz` e `GET /readyz` são as **únicas** rotas sem autenticação -
exceção acordada com o Tech Lead e registrada no CA-02 da issue #11.

O motivo: a sonda é chamada pelo orquestrador, que não tem token, e precisa
responder mesmo quando o Firebase Auth está fora do ar. Uma sonda que exigisse
token transformaria uma falha de autenticação em reinício em massa da
aplicação. Nenhuma das duas expõe dado de cliente - nem a mensagem do 503.

Os testes de autorização cobrem as duas pelo lado oposto: provam que respondem
sem token, o que impede alguém de "consertar" a lista de rotas protegidas
incluindo-as por engano.

## Rotas

| Método | Rota | Jornada |
|---|---|---|
| GET | `/healthz` | liveness - responde sem tocar em dependência |
| GET | `/readyz` | readiness - verifica o Firestore; 503 se ele não responde |
| GET POST | `/v1/unidades` | J1 - unidades da rede (GET paginado; POST exige `codigo` único na empresa) |
| GET PATCH | `/v1/unidades/{id}` | J1 - consulta e edição; `ativa: false` desativa sem apagar o histórico |
| GET | `/v1/fontes` | J1 - catálogo de fontes vigentes |
| GET | `/v1/fontes/versoes`, `/v1/fontes/versoes/{versao}` | J1 |
| GET POST | `/v1/consumos` | J2 - lançamento mensal (GET paginado; POST cria a revisão 1, 409 se já existe) |
| GET | `/v1/consumos/{id}` | J2 - revisão vigente |
| POST | `/v1/consumos/{id}/corrigir` | J2 - nova revisão com outra quantidade (exige `motivo` e `revisao_base`) |
| POST | `/v1/consumos/{id}/cancelar` | J2 - cancelamento lógico, definitivo (exige `motivo` e `revisao_base`) |
| GET | `/v1/consumos/{id}/revisoes` | J2 - histórico de revisões |
| POST | `/v1/consumos/{id}/recalculo?revisao=N` | J3 - refaz a conta de qualquer revisão |
| GET | `/v1/consolidado` | J3 [obsoleto] - preferir `/v1/agregados` |
| POST | `/v1/empresas` | CA-01 - cadastra empresa com código único |
| GET | `/v1/empresas/{codigo}` | CA-01 - consulta disponibilidade de código |
| POST | `/v1/onboarding/resgate` | Onboarding - resgate de convite |
| GET | `/v1/onboarding/acesso` | Onboarding - tenant e papel ativos |

Contrato completo em [`docs/api/openapi.yaml`](../docs/api/openapi.yaml),
gerado a partir do código:

```bash
python -c "import yaml, sys; sys.path.insert(0,'.'); from app.main import app; \
  yaml.safe_dump(app.openapi(), open('../docs/api/openapi.yaml','w'), \
  allow_unicode=True, sort_keys=False)"
```

## Números são texto

No JSON e no Firestore, toda quantidade e todo resultado trafegam como
**string**: `"quantidade": "1500.5"`, não `1500.5`.

Um número decimal em JSON chega como ponto flutuante binário e já chegou
impreciso - `1500 * 0.0385` dá `57.74999999999999` em float. A API **recusa**
float na entrada, com 422, em vez de converter: aceitar congelaria o erro com
aparência de exatidão.

O front precisa converter antes de fazer conta (`Number(x)` ou uma biblioteca
decimal). Razão completa em
[ADR-009](../docs/arquitetura/decisoes_adrs/0009-aritmetica-decimal-e-arredondamento.md),
e os valores conferidos à mão em
[`docs/dados/exemplos-conferidos.md`](../docs/dados/exemplos-conferidos.md).

## Escritas: revisões, conflitos e reenvio

Lançamento nunca é sobrescrito. `POST /v1/consumos` cria a revisão 1; mudar
depois é `/corrigir` ou `/cancelar`, que gravam a revisão seguinte e guardam a
anterior ([ADR-012](../docs/arquitetura/decisoes_adrs/0012-revisoes-de-lancamento.md)).

Toda alteração manda `revisao_base`, a revisão que a tela tinha quando a pessoa
começou a editar. Se outra pessoa alterou antes, a resposta é **409**: o front
recarrega o lançamento em vez de apagar a correção alheia.

Reenvio de rede é tratado pelo cabeçalho `Idempotency-Key`: mesma chave e mesmo
corpo em 24 h devolvem a resposta anterior sem gravar de novo; mesma chave com
corpo diferente dá 409. Gere **uma chave por intenção do usuário** (um clique
em salvar), não por requisição
([ADR-014](../docs/arquitetura/decisoes_adrs/0014-idempotencia-por-cabecalho.md)).

## Testes

```bash
pytest           # suíte completa, sem dependência externa
ruff check .     # lint
```

Nada é pulado. Os testes de fluxo e de isolamento usam um dublê de Firestore
em memória (`tests/duble_firestore.py`), com banco limpo a cada teste - antes
dependiam do emulador e, sem ele, eram pulados, o que significava que nunca
rodavam na pipeline.

| Arquivo | O que prova |
|---|---|
| `test_dominio_numeros.py` | fronteira Decimal: float recusado, texto aceito |
| `test_dominio_competencia.py` | formato AAAA-MM, piso 2025-01, teto no mês corrente |
| `test_dominio_calculo.py` | a conta, a ordem das operações, o arredondamento |
| `test_dominio_agregacao.py` | igualdade exata por unidade, região e escopo; mediana e alertas |
| `test_autorizacao.py` | rotas protegidas × 4 cenários: sem token, expirado, papel errado, empresa errada |
| `test_api_validacao.py` | entrada inválida barrada antes de chegar ao banco |
| `test_api_consumos.py` | fluxo HTTP → domínio → persistência → HTTP |
| `test_api_autoria.py` | autoria (UID e data UTC) na criação e correção de registros |
| `test_api_empresas.py` | cadastro com código único e conflito 409 |
| `test_api_snapshots.py` | geração idempotente, versionamento, paginação 20/100 e comparação |
| `test_api_paginacao.py` | listas limitadas; percorrer tudo não repete nem pula item |
| `test_convites.py` | resgate de convite e atribuição de claims |
| `test_isolamento_tenant.py` | empresa B não lê, não lista e não escreve na empresa A |

A verificação de assinatura do token é substituída nos testes, por uma persona
num cabeçalho. É deliberado: conferir assinatura é código do Firebase, já
testado por eles; o que precisamos provar é a nossa autorização. A verificação
real, as regras do Firestore e os índices são exercitados contra o emulador
pelo QA, na issue #24.

## Estrutura

```
app/
├── main.py              aplicação e montagem das rotas
├── config.py            configuração vinda do ambiente
├── auth.py              verificação do token e identidade
├── db.py                cliente do Firestore e caminhos por tenant
├── models.py            contratos de entrada e saída
├── dominio/             regras puras, sem FastAPI e sem banco
│   ├── numeros.py       fronteira Decimal e arredondamento
│   ├── unidades.py      conversão entre unidades de medida
│   ├── competencia.py   validação de AAAA-MM
│   ├── calculo.py       o motor: calcular, recalcular, somar, mediana
│   ├── agregacao.py     agregados por unidade, região e escopo; comparação
│   └── erros.py         erros de domínio com mensagem para o usuário
├── routers/             uma rota por recurso
└── services/
    ├── autoria.py       carimbo de criação/alteração e hora UTC
    ├── convites.py      resgate de convite e claims de acesso
    ├── empresas.py      cadastro e busca por código único
    ├── fatores.py       leitura do catálogo versionado
    ├── paginacao.py     paginação por cursor
    ├── persistencia.py  tradução domínio ↔ documento do Firestore
    └── snapshots.py     geração e leitura de snapshots imutáveis
```

`dominio/` não importa FastAPI nem Firestore. É o que permite testar a conta
sem subir nada - e o motivo de `test_dominio_calculo.py` rodar em
milissegundos.

## Listas são paginadas

`GET /v1/unidades` e `GET /v1/consumos` nunca devolvem tudo. A resposta é um
envelope:

```json
{
  "itens": [ ... ],
  "total_na_pagina": 20,
  "limite": 20,
  "proximo_cursor": "loja-asa-norte_2026-01_eletricidade"
}
```

`limite` tem padrão 20 e máximo 100, em todas as listagens. Para a próxima página, mande
`?cursor=<proximo_cursor>`. Quando `proximo_cursor` vem `null`, acabou - esse é
o único sinal de fim, e a última página nunca devolve cursor.

A paginação é por cursor e não por número de página porque o conjunto muda
enquanto alguém navega: um lançamento novo faz toda "página 3" seguinte repetir
ou pular item. O cursor marca onde parou. É também o que o Firestore cobra mais
barato - `offset` paga a leitura dos documentos que descarta.

Um cursor de outra empresa devolve 400: ele é resolvido sob o caminho de quem
chama, onde aquele documento não existe.

## Agregados e snapshots (J4)

O dashboard não varre os consumos. Ele lê **snapshots**: totais por unidade,
região, mês e escopo, gravados num momento explícito.

| Método | Rota | O que faz |
|---|---|---|
| POST | `/v1/snapshots` | Gera o snapshot de uma competência — **a única rota que grava** |
| GET | `/v1/snapshots` | Lista os snapshots, paginado |
| GET | `/v1/snapshots/{id}` | Cabeçalho com totais por região e escopo |
| GET | `/v1/snapshots/{id}/unidades` | Linhas por unidade na ordem do ranking, paginado, filtros `regiao` e `unidade_id` |
| GET | `/v1/snapshots/{id}/comparacao` | Ranking e desvio contra a mediana |
| GET | `/v1/snapshots/{id}/exportar.csv` | Relatório em CSV (J5) |
| GET | `/v1/snapshots/{id}/exportar.pdf` | Relatório em PDF (J5) |
| GET | `/v1/agregados?competencia=` | Atalho: a versão vigente da competência |

**Leitura nunca grava.** Competência sem snapshot responde 404 com a instrução
de gerar — não gera sozinha. Um `GET` que escreve torna o custo imprevisível e
faz duas telas abertas disputarem o mesmo documento.

**Reenviar não duplica.** Cada snapshot carrega a impressão digital do seu
conteúdo. Gerar de novo sem mudança nos lançamentos devolve 200 com
`criado: false` e o snapshot que já existe. Se algum lançamento mudou, nasce a
versão seguinte e a anterior fica — snapshot nunca é editado nem apagado.

**Região é a macrorregião do IBGE** (DF → Centro-Oeste); UF desconhecida cai em
`--`. Cada linha diz quais fontes esperadas ainda faltam (`pendencias`); loja
ativa sem lançamento aparece com zero e sem posição no ranking. A mediana usa
só lojas ativas com todas as fontes esperadas lançadas.

**Exportação sai do snapshot**, nunca do dado vivo: CSV e PDF mostram os mesmos
números do dashboard, e exportar de novo muda só `exportado_em`
([ADR-013](../docs/arquitetura/decisoes_adrs/0013-exportacao-de-snapshots.md)).

Razão completa em
[ADR-010](../docs/arquitetura/decisoes_adrs/0010-snapshots-de-agregados.md).

O `GET /v1/consolidado` continua funcionando, marcado como obsoleto: ele
recalcula varrendo os consumos a cada chamada, que é o custo que o J4 elimina.

## Decisões registradas

Os números dos ADRs deste repositório são locais e não correspondem
automaticamente aos de `documentacao`.

- [ADR-005](../docs/arquitetura/decisoes_adrs/0005-versionamento-de-fatores.md) - fatores imutáveis e versionados
- [ADR-006](../docs/arquitetura/decisoes_adrs/0006-idempotencia-de-lancamentos.md) - idempotência dos lançamentos (substituído pelos ADR-012 e ADR-014)
- [ADR-007](../docs/arquitetura/decisoes_adrs/0007-modelo-de-dados-multi-tenant.md) - isolamento entre empresas
- [ADR-009](../docs/arquitetura/decisoes_adrs/0009-aritmetica-decimal-e-arredondamento.md) - aritmética decimal e arredondamento
- [ADR-010](../docs/arquitetura/decisoes_adrs/0010-snapshots-de-agregados.md) - snapshots de agregados
- [ADR-011](../docs/arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md) - plano custo zero e operação no Render
- [ADR-012](../docs/arquitetura/decisoes_adrs/0012-revisoes-de-lancamento.md) - revisões, correção e cancelamento
- [ADR-013](../docs/arquitetura/decisoes_adrs/0013-exportacao-de-snapshots.md) - exportação CSV e PDF
- [ADR-014](../docs/arquitetura/decisoes_adrs/0014-idempotencia-por-cabecalho.md) - idempotência por `Idempotency-Key`

## Dois detalhes que custam tempo quando esquecidos

O container sobe com `--host 0.0.0.0`. Dentro de um container, `127.0.0.1`
responde só a ele mesmo e a porta publicada no host não alcança nada.

O `.env` nunca vai para o Git - só o `.env.example`. O `.gitignore` já bloqueia
`.env` e qualquer JSON de conta de serviço.
