# Rastreabilidade de requisitos e testes — CP3 e CP4

**Atualização:** 03/12/2026

**Responsável:** Felipe Moreira (@Bipelipe)

**Issue:** [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37)

**Relatório:** [Resultados e pendências do CP3](relatorio-testes-v1.md)

## Matriz candidata CP4 — issue #50

**Código avaliado:** `56d2efa`; [relatório formal e limites de aceite](testes/relatorio-56d2efa.md). Esta seção atualiza a rodada local; o histórico CP3 abaixo conserva seu contexto e não representa pendências atuais da issue #37, que já foi encerrada.

| ID vigente no backlog | Comportamento e evidência automatizada | Resultado local / limite de aceite |
| --- | --- | --- |
| CT-M01 | Cadastro, duplicidade, edição, fontes e desativação: `test_api_unidades_j1.py`, `real.spec.ts` | Aprovados; confirmação pública do candidato pendente |
| CT-M02 | Inventário de rotas, papéis, duas empresas e Rules: `test_autorizacao.py`, `test_isolamento_tenant.py`, `qa/test_deny_all.py` | Suíte backend e 9 casos deny-all aprovados |
| CT-M03 | Competência, zero, tetos, medidas, duplicidade e janela idempotente: `test_api_validacao.py`, `test_api_idempotencia.py` | Aprovados; avaliação de usabilidade com três participantes não foi executada nesta rodada |
| CT-M04 | Vigência/imutabilidade de fatores: `test_api_consumos.py`, `test_seed.py` | Aprovados; exemplos exportados usam fator sintético `qa` |
| CT-M05 | Decimal, conversão, reprodução e arredondamento: `test_dominio_calculo.py`, `test_dominio_numeros.py`, E2E real | Aprovados; resultado original preservado após correção |
| CT-M06 | Aprovação, fechamento e reabertura | ID reservado e fora do MVP, conforme backlog; não implementado nem marcado aprovado |
| CT-M07 | Correção com motivo/revisão-base e concorrência: `test_api_revisoes.py`, `test_concorrencia.py`, E2E real | Aprovados |
| CT-M08 | Snapshot, competência, macrorregião, filtros, paginação e totais: `test_api_snapshots.py`, `validar_j4_emulador.py` | Aprovados; total 400, regiões 200/200 e versões preservadas |
| CT-M09 | Origem, autor, data e fator: `test_api_autoria.py`, testes de consumo e reprodução | Aprovados; conferência manual pelo PO de cinco exemplos permanece distinta da cobertura automatizada |
| CT-M10 | CSV/PDF do mesmo snapshot e reexportação: `test_api_exportacao_csv.py`, `test_api_exportacao_pdf.py`, E2E real J5 | Aprovados; exemplos CSV/PDF anexados ao relatório |
| CT-M11 | Cancelamento lógico, motivo, histórico e reserva da chave: suíte de revisões e idempotência, E2E real | Aprovados; cancelamento não apaga origem |
| CT-M12 | Elegibilidade, ranking, mediana, zero e ±50%: `test_dominio_agregacao.py`, roteiro J4 | Aprovados; alerta usa desvio antes do arredondamento |

Os IDs e a exclusão CT-M06 foram conferidos no [backlog vigente](https://github.com/AI-Lab-G5/documentacao/blob/main/docs/backlog/MoSCoW.md). Cobertura não equivale ao aceite integral de uma história. CI remoto, comparação visual, revisão com Thomas e candidato publicado são acompanhados no relatório. Rollback e backup de produção foram executados individualmente por Felipe em 07/12, com smoke de volta aprovado: 194 s para restaurar e 109 s para retornar à baseline. Os JSONs/epochs locais foram anexados e os tempos recalculados; a validação de Luís permanece pendente, conforme [runbook](runbook-rollback.md).

## Referências e limites da avaliação

- Produção retestada: `641b998`.
- [CI, deploys e smokes finais](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46974134921).
- Correção CORS publicada pelos PRs #64/#65.
- [Registro do reteste público](https://github.com/AI-Lab-G5/CarbonTrace/issues/37#issuecomment-7361158699).
- Candidata anterior, referência histórica: `55c1c24`.
- Evidências de FinOps: commit `208cc13`.
- Integração: [PR #61](https://github.com/AI-Lab-G5/CarbonTrace/pull/61).
- [CI da candidata](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46832174732).
- Produção na coleta inicial de autorização e FinOps: `1ccce08`.
- [Deploys e smokes de produção](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46767236645).

Esta matriz registra os comportamentos efetivamente conferidos.
Teste automatizado aprovado, validação local e aceite público são
resultados distintos. As verificações públicas anteriores não aprovam
automaticamente a nova candidata.

Os IDs seguem o [backlog do produto](https://github.com/AI-Lab-G5/documentacao/blob/main/docs/backlog/MoSCoW.md).

## J1–J3: recortes conferidos

| Critério / comportamento | Teste ou verificação | Resultado e limite |
| --- | --- | --- |
| CT-M01 — código, duplicidade e campos cadastrais | [test_api_unidades_j1.py](../backend/tests/test_api_unidades_j1.py), [test_api_validacao.py](../backend/tests/test_api_validacao.py) | Suíte automatizada aprovada; smoke público utilizou unidade existente e não atesta todos os casos cadastrais |
| CT-M01 — edição cadastral e fontes esperadas | Testes de PATCH em `test_api_unidades_j1.py`; edição local do Centro de Distribuicao | Edição local conferida; fontes preservadas |
| CT-M01 — listagem e estados da interface | [jornadas.spec.tsx](../frontend/tests/jornadas.spec.tsx), conferência local de Unidades | Testes aprovados; unidade existente utilizada no smoke público final |
| CT-M02 — token ausente, inválido e expirado | [test_autorizacao.py](../backend/tests/test_autorizacao.py), consultas públicas registradas no relatório | HTTP 401 nos casos públicos executados |
| CT-M02 — papel permitido e recusado | [validar_papel_publico.py](../backend/scripts/validar_papel_publico.py) | Controle 200 e papel recusado 403; claims permanentes preservadas |
| CT-M02 — isolamento e acesso direto ao banco | [test_isolamento_tenant.py](../backend/tests/test_isolamento_tenant.py), [test_deny_all.py](../qa/test_deny_all.py), verificações públicas | Suíte aprovada; acessos públicos alheios recusados e leitura direta de fatores bloqueada |
| CT-M03 — mês, quantidade e medida | [test_api_validacao.py](../backend/tests/test_api_validacao.py), [test_dominio_competencia.py](../backend/tests/test_dominio_competencia.py) | Suíte aprovada; quantidade negativa recusada também no reteste público final |
| CT-M03 — coleta explícita de zero | Consumo local de 0 kWh no Centro de Distribuicao | Aceito como coleta; distinguido de ausência de lançamento |
| CT-M04 — fatores versionados | [test_api_consumos.py](../backend/tests/test_api_consumos.py), [test_seed.py](../backend/tests/test_seed.py) | Suíte aprovada; roteiro integrado utilizou v2 |
| CT-M05 — cálculo decimal | [test_dominio_calculo.py](../backend/tests/test_dominio_calculo.py), [test_dominio_numeros.py](../backend/tests/test_dominio_numeros.py) | Suíte aprovada; 100 kWh resultaram em 4.260 kgCO2e e 1 L de diesel em 2.600 kgCO2e |
| CT-M09 — origem, versão e autoria | [test_api_autoria.py](../backend/tests/test_api_autoria.py), testes de consumo e cálculo | Testes automatizados aprovados; conferência pública detalhada de autoria não registrada |

A tabela descreve recortes testados, sem declarar o aceite integral
de cada história do MVP. Correção completa, cancelamento e J5 seguem
acompanhados no escopo posterior, conforme os limites da #37.

## J4: consolidação e snapshots

Referências:

- [test_api_snapshots.py](../backend/tests/test_api_snapshots.py)
- [test_dominio_agregacao.py](../backend/tests/test_dominio_agregacao.py)
- [Roteiro integrado no emulador](../backend/scripts/validar_j4_emulador.py)

| Critério / comportamento | Teste ou cenário | Resultado |
| --- | --- | --- |
| CT-M08 — geração explícita | `test_gerar_cria_a_primeira_versao`, `test_leitura_nunca_gera_snapshot`; consulta anterior à geração no roteiro | Aprovado automaticamente e no emulador |
| CT-M08.1 — totais e pendências | `test_recortes_batem_com_o_total_pela_api`, `test_completude_congela_fontes_e_distingue_zero_de_ausencia` | Aprovado; interface local mostrou ausência, zero explícito e coleta completa |
| CT-M08.2 — versão salva preservada | `test_versao_anterior_e_preservada`; correção pela API e nova geração no roteiro | Aprovado; snapshot anterior manteve seus dados |
| CT-M08.3 — soma exata | `test_fracoes_decimais_sobrevivem`; roteiro com 0.101 + 0.202 + 0.303 | Aprovado; total 0.606 |
| CT-M08.4 — paginação | `test_total_nao_depende_da_pagina`, `test_percorrer_as_paginas_cobre_a_rede`; páginas de uma unidade no roteiro | Aprovado; três unidades sem duplicação, soma 400 e limite 101 recusado |
| CT-M08.5 — competência e região | `test_meses_sao_independentes`, `test_regiao_e_a_macrorregiao_do_ibge`; cenário 100/100/200 | Aprovado; total 400, Sudeste 200 e Sul 200, sem contaminação entre meses |
| CT-M08 — filtros de região e unidade | `test_filtro_por_regiao`, `test_filtro_por_unidade`; filtro regional e UF no roteiro | Aprovado automaticamente e no emulador |
| CT-M02.2 aplicado a J4 — empresa alheia | Testes de isolamento em `test_api_snapshots.py`; roteiro integrado e consultas públicas | Empresa B não recebeu snapshots/agregados da empresa A |

## J4: ranking e mediana

Referência adicional:
[test_dominio_agregacao_cadastro.py](../backend/tests/test_dominio_agregacao_cadastro.py).

| Critério / comportamento | Teste ou cenário | Resultado |
| --- | --- | --- |
| CT-M12.1 — elegibilidade | `test_so_ativa_com_coleta_completa_e_elegivel`; cenário de coleta parcial no roteiro | Aprovado; unidade incompleta excluída da mediana |
| CT-M12.1 — ordenação e desempate | `test_empate_desempata_pelo_codigo_e_nao_pelo_id`, `test_comparacao_desempata_pelo_codigo` | Aprovado na suíte |
| CT-M12.2 — limite exato de 50% | `test_cinquenta_por_cento_exato_nao_alerta`; fevereiro no roteiro | Aprovado; ±50% sem alerta |
| CT-M12.2 — desvio acima de 50% | `test_alerta_usa_desvio_sem_arredondamento`; cenário 49.999/100.000/150.001 | Aprovado; extremos com alerta |
| CT-M12.3 — comparação indisponível | `test_comparacao_indisponivel_com_menos_de_tres`, `test_mediana_zero_deixa_a_comparacao_indisponivel` | Aprovado na suíte e no roteiro |
| CT-M12 — histórico da comparação | Roteiro de mudança das fontes esperadas | Nova comparação indisponível com dois elegíveis; comparação anterior preservada |

## Conferência manual do dashboard local

| Verificação | Resultado |
| --- | --- |
| Janeiro, v1 sem consumos | Total 0.000; três unidades pendentes; mediana indisponível |
| Janeiro, v2 | Total 4.260; duas pendentes; v1 preservada em zero |
| Janeiro, v3 | Total 11.120; Centro-Oeste 8.520; Sudeste 2.600; mediana 4.260; nenhuma pendente |
| Filtro por unidade | Somente a unidade escolhida nas linhas; total geral e mediana preservados |
| Filtro regional Sudeste | Somente o Centro de Distribuicao nas linhas; total geral e mediana preservados |
| F5 | Competência, versão, filtro e valores permaneceram |

Os resultados locais constam do [relatório](relatorio-testes-v1.md).
O dashboard público foi conferido na publicação integrada: novembro v3
com total 6.860 e persistência após F5. No reteste de `641b998`,
dezembro `2026-12_v001` apresentou total 4.260, Diesel pendente e
mediana indisponível com menos de três elegíveis. O cold start levou
18 segundos, medidos manualmente, sem falhas relatadas.

## Critérios operacionais da issue #37

| CA | Evidência disponível | Situação / pendência |
| --- | --- | --- |
| CA-01 — ambiente | URLs públicas, produção sem emuladores, Rules deny-all e FinOps | Ambiente publicado e conferido |
| CA-02 — preview | PR #66; CI `47013155216`; canal homolog; preflight 200; novo login, cadastro, consumo, F5 e dashboard | Validação funcional aprovada; implementação aguarda revisão e integração do PR |
| CA-03 — merge para produção | CI `46974134921`, Hosting e Render publicados com smokes por SHA | Aprovado na produção `641b998` |
| CA-04 — segredos | Credencial runtime protegida e Gitleaks aprovado | Thomas confirmou possuir aprovação das adaptações, segundo Felipe; vincular evidência em #33/#34 e ADR-011 |
| CA-05 — saúde e monitoramento | Teste local 200/503/200; prontidão corrigida e publicada; logs, monitor e e-mail | Evidências registradas; manter monitor ativo |
| CA-06 — produto e autorização públicos | Verificações 401/403/404 e controles positivos; consumo válido, entrada negativa e dashboard públicos | Smoke concluído nos recortes registrados; correção CORS retestada |
| CA-07 — J4 e cold start | Roteiro no emulador, interface local e dashboard público; cold start manual de 18 s | Aprovado nos cenários registrados |
| CA-08 — registros e custos | FinOps, capturas, relatório e matriz atualizados com o reteste | Integrar atualização e registrar conferência final do PO, adaptações e escopo da demo |

O [runbook de rollback](runbook-rollback.md) está vinculado à operação
da #34. O ensaio permanece no escopo posterior da #50.

## Histórico e pendências preservadas

A [matriz do CP2 de 06/11/2026](rastreabilidade-cp2-2026-11-06.md)
foi preservada como registro da revisão `5a35330`.
Suas conclusões não são transferidas automaticamente à candidata atual.

O inventário de bugs também contém avaliações de versões anteriores.
Não se declara ausência global de defeitos na candidata por herança
desse inventário.

A configuração do proxy do frontend no Compose ainda requer triagem:
o teste manual foi concluído utilizando Vite local com Node 24.

Segundo Felipe, Thomas confirmou possuir a aprovação das exceções.
A vinculação dessa evidência ainda está pendente no
[ADR-011](arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md)
e em #33/#34.
