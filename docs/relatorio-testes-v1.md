# Relatório de testes v1 — CP3

**Projeto:** CarbonTrace

**Atualização:** 03/12/2026

**Responsável:** Felipe Moreira (@Bipelipe)

**Issue:** [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37)

**Situação:** validações locais e reteste público concluídos nos recortes
registrados, incluindo o preview funcional do PR #66. O vínculo da
aprovação das adaptações e a conferência final do PO permanecem pendentes.

## Escopo e versões

Este relatório reúne as evidências do CP3. As entregas adicionais do CP4
continuam acompanhadas na issue #50.

| Referência | Revisão / evidência |
| --- | --- |
| Código publicado e retestado | `641b998` |
| CI, deploys e smokes finais | [46974134921](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46974134921) |
| Publicação da correção CORS | PRs #64 e #65 |
| Candidata anterior, referência histórica | `55c1c24` |
| FinOps e dez capturas versionadas | `208cc13` |
| PR de integração | [#61](https://github.com/AI-Lab-G5/CarbonTrace/pull/61) |
| CI da candidata | [46832174732](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46832174732) |
| Produção na coleta inicial de autorização e FinOps | `1ccce08` |
| CI de produção com deploys e smokes aprovados | [46767236645](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46767236645) |

As capturas e retestes de 02/12 não representam execução retroativa
da demo prevista para novembro. A aprovação da candidata não substitui
a conferência da versão efetivamente publicada.

## Ambientes

- Local: backend Python 3.12 no Docker Compose, Firebase Auth e Firestore
  Emulators, projeto `demo-carbontrace`.
- Frontend local: Vite com Node 24 e npm 11, encaminhando `/api` ao backend.
- Produção: Firebase Hosting/Auth/Firestore Spark, projeto `carbontrace-c6fd6`,
  e um serviço Docker Render Free.
- Frontend público: https://carbontrace-c6fd6.web.app
- API pública: https://carbontrace-api-tyn2.onrender.com

Seeds grandes, roteiro integrado e testes completos foram executados
localmente. As verificações na nuvem utilizaram dados sintéticos mínimos.

## Resultados automatizados

| Verificação | Resultado |
| --- | --- |
| Ruff do backend | Aprovado |
| Pytest completo após a correção CORS | 593 aprovados, 1 aviso |
| ESLint do frontend | Aprovado |
| Vitest | 74 aprovados |
| Testes de decimais com Node | 2 aprovados |
| TypeScript e build Vite | Aprovados |
| Auditoria npm após atualização | Zero vulnerabilidades reportadas |
| Gitleaks e deny-all no CI de referência | Aprovados |
| Roteiro integrado J4 no emulador | Concluído sem falhas na última execução |

A rodada anterior tinha 591 testes aprovados. A correção CORS adicionou
dois testes de preflight: cabeçalho de idempotência permitido e origem
desconhecida recusada, em `backend/tests/test_seguranca_cors.py`.

O aviso do backend refere-se à depreciação de uma interface do AnyIO
utilizada pelo TestClient. Os avisos de canvas no frontend não impediram
os testes.

A auditoria npm foi executada localmente. Este resultado não representa
a existência de um job bloqueante `security-audit` no CI.

## J4 integrado no emulador

Roteiro: [validar_j4_emulador.py](../backend/scripts/validar_j4_emulador.py).

Comando: `docker compose exec -T backend python scripts/validar_j4_emulador.py`.

| Cenário | Resultado |
| --- | --- |
| 100/100/200 kgCO2e | Total 400; Sudeste 200; Sul 200; mediana 100 |
| Competências independentes | Janeiro não foi contaminado por fevereiro |
| Paginação | Três unidades percorridas sem duplicação; soma preservada |
| Filtros | Macrorregião, UF traduzida para região e unidade conferidos |
| Limite de paginação | Limite 101 recusado com HTTP 422 |
| Reenvio sem alteração | Snapshot existente reutilizado |
| Correção de consumo | Revisão 2; novo snapshot total 401; anterior preservado |
| Frações | Soma exata de 0.101 + 0.202 + 0.303 = 0.606 |
| Mediana indisponível | Mediana zero e menos de três elegíveis tratados |
| Alertas | ±50% exato sem alerta; desvios acima de 50% com alerta |
| Coleta parcial | Fonte pendente excluiu unidade da mediana |
| Histórico | Comparação do snapshot anterior permaneceu preservada |
| Isolamento | Empresa B não acessou snapshots/agregados da empresa A |

## Conferência manual da interface local

Conta de demonstração da empresa A, competência janeiro de 2026:

| Versão | Total kgCO2e | Pendências | Mediana |
| --- | ---: | ---: | --- |
| v1, sem lançamentos | 0.000 | 3 | Indisponível |
| v2, eletricidade da Loja Asa Norte | 4.260 | 2 | Indisponível |
| v3, três unidades completas | 11.120 | 0 | 4.260 |

Na v3:

- Centro-Oeste: 8.520 kgCO2e.
- Sudeste: 2.600 kgCO2e.
- Escopo 1: 2.600 kgCO2e.
- Escopo 2: 8.520 kgCO2e.
- Zero explícito de eletricidade no centro foi aceito como coleta.
- Filtro de unidade e filtro regional reduziram as linhas exibidas,
  preservando o total geral e a mediana.
- Competência, versão e filtro regional permaneceram após F5.
- A versão 1 continuou zerada após a criação das versões seguintes.

## Verificações públicas executadas

Estas verificações foram realizadas na produção anterior à publicação
da candidata do PR #61.

| Verificação | Resultado |
| --- | --- |
| Rotas protegidas sem token | HTTP 401 |
| Token inválido | HTTP 401 |
| Token expirado | HTTP 401 com orientação para entrar novamente |
| Conta válida da empresa A | HTTP 200 e vínculo `empresa-a` |
| Conta válida da empresa B | HTTP 200 e vínculo `empresa-b` |
| Papel não permitido | HTTP 403 em acesso, unidades e consumos |
| Unidade de outra empresa | HTTP 404, com correlação por requestId |
| Snapshots da empresa A consultados pela B | Listagem vazia e detalhes HTTP 404 |
| Agregados da empresa A consultados pela B | HTTP 404 |
| Controle positivo de agregados da empresa A | HTTP 200, total 6.860 kgCO2e |
| Acesso direto ao documento fatores/v2 sem autorização | HTTP 403 |

O total público de 6.860 corresponde a 4.260 de eletricidade e 2.600
de diesel. Persistência após recarga e entrada negativa foram conferidas
na rodada pública anterior.

Roteiro de papel:
[validar_papel_publico.py](../backend/scripts/validar_papel_publico.py).

O roteiro usa configuração local protegida, não imprime tokens e confere
a preservação das claims permanentes da conta de teste.

## Reteste público final de 02/12/2026

Versão publicada: `641b998`, após a correção CORS dos PRs #64/#65.

- [CI, deploys e smokes aprovados](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46974134921).
- [Registro da execução na issue #37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37#issuecomment-7361158699).

| Verificação | Resultado |
| --- | --- |
| Preflight com `Idempotency-Key` | HTTP 200 após a correção |
| Quantidade negativa | Recusada pela interface |
| Consumo válido de dezembro | 100 kWh salvos; emissão de 4.260 kgCO2e |
| Dashboard de dezembro | `2026-12_v001`, total 4.260; Sudeste e escopo 2 com 4.260 |
| Completude de dezembro | Coleta parcial; Diesel pendente |
| Mediana pública | Indisponível com menos de três unidades elegíveis |
| Novembro, conferido na publicação integrada anterior | v3 com total 6.860; valores e seleção preservados após F5 |
| Cold start de `641b998` | 18 segundos, medidos manualmente, sem falhas relatadas |

O cold start foi medido após pausar o monitor e aguardar 20 minutos
sem acessar a aplicação/API. O resultado mede a retomada percebida
na interface; não representa p95 nem teste de carga.

O smoke público utiliza dados mínimos e complementa os testes locais.
Não comprova todos os campos cadastrais, detalhes de autoria ou
fluxos adicionais do CP4.

## Validação funcional do preview — PR #66

- PR: https://github.com/AI-Lab-G5/CarbonTrace/pull/66
- CI aprovado: https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/47013155216
- Commit avaliado: `48353d3`.
- SHA de integração publicado em version.json:
  `f01e7e77d9a7fd6deb26ad276b54745503ef6357`.
- Preview: https://carbontrace-c6fd6--homolog-z6ab9hpt.web.app
- Infraestrutura compartilhada conforme complemento do ADR-011.

| Verificação | Resultado |
| --- | --- |
| Publicação automática | Aplicação completa publicada após os checks |
| Preflight com Idempotency-Key | HTTP 200; origem exata autorizada |
| Correlação do preflight | requestId `4cc8a32a-bea2-4bee-bd5b-314ffcf76d56` |
| Autenticação | Saída e novo login pelo preview concluídos; Unidades acessível |
| Cadastro | Loja QA Preview cadastrada |
| Consumo | Dezembro de 2026: 100 kWh, fator v2 de 0.0426, resultado 4.260 kgCO2e, revisão 1 |
| Persistência | Consumo permaneceu após F5 |
| Dashboard | Loja QA Preview 4.260 + Loja Demo Centro 4.260 = total 8.520 kgCO2e |
| Pendências | Diesel pendente na Loja Demo Centro; comparação indisponível com menos de três elegíveis |

Os testes utilizaram dados sintéticos de demonstração. O preview
compartilha Auth, Firestore e a API publicada na main.
A validação funcional não substitui a revisão do PR nem a evidência
de aprovação das adaptações pelo professor.

## Saúde, falha e recuperação

Com o emulador desligado:

- `/healthz`: HTTP 200 em aproximadamente 0,014 s.
- `/readyz`: HTTP 503 em aproximadamente 0,126 s.
- Resposta de indisponibilidade genérica, sem detalhes internos.

Após restaurar o emulador e o seed, `/readyz` voltou a HTTP 200 sem
reiniciar o backend. A consulta bem-sucedida levou aproximadamente
0,018 s; esse valor não mede o tempo total de recuperação.

A correção limita a consulta do Firestore a 3 segundos e desabilita
as tentativas automáticas nessa sonda. Foi integrada pelo PR #61 e
está incluída na produção `641b998`, com smoke de prontidão aprovado.

Logs JSON públicos foram conferidos com gravidade, requestId, rota,
status, latência e tenantId, sem tokens ou corpos de requisição.

## Monitoramento, custos e cold start

- UptimeRobot ativo em `/readyz`, intervalo de 5 minutos.
- Notificação de teste enviada e recebida por e-mail em 02/12/2026.
- Evidências de Spark, ausência de faturamento vinculado, Render Free,
  ausência de cartão e cobranças do mês em US$ 0:
  [FinOps](finops/README.md).
- Cold start anterior: 21,10 segundos, preservado como histórico.
- Reteste da produção `641b998`: 18 segundos, medidos manualmente,
  sem falhas relatadas.

O monitor de disponibilidade e os logs são adaptações do Plano Custo Zero.
Não representam alertas Cloud Monitoring de 5xx e p95.

## Falhas encontradas e tratamento

| Ocorrência | Tratamento / situação |
| --- | --- |
| `/readyz` aguardava mais de 15 segundos durante falha | Corrigido, retestado localmente e publicado; smoke aprovado |
| Salvamento público bloqueado pelo preflight CORS | `Idempotency-Key` permitido; dois testes adicionados; PRs #64/#65 publicados; preflight 200 e salvamento válido retestados |
| Frontend do Compose retornou 502, com backend saudável | Interface validada por Vite local; causa da configuração do proxy do container ainda requer triagem |
| Preview exibia homologação indisponível | Canal homolog publicado pelo PR #66; CORS, login, cadastro, consumo, F5 e dashboard validados |

Não se declara ausência global de bugs na candidata apenas com base
no inventário de uma versão anterior.

## Pendências para o aceite final da #37

- Vincular a aprovação das exceções pelo professor em #33/#34 e no
  ADR-011. Segundo Felipe, Thomas confirmou possuir essa aprovação;
  o vínculo documental ainda precisa ser registrado.
- Integrar esta atualização do relatório e da matriz e registrar a
  conferência final do PO, incluindo o escopo da demo e das adaptações.

O [runbook de rollback](runbook-rollback.md) documenta a operação;
o ensaio permanece no escopo posterior da #50.

A causa do proxy 502 no frontend do Compose permanece em triagem.
O teste manual local foi concluído com Vite; não se declara esse
defeito corrigido.

As pendências não são contabilizadas como testes aprovados.
Os retestes de dezembro não comprovam retroativamente a demo de novembro.
