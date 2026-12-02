# Relatório de testes v1 — CP3

**Projeto:** CarbonTrace

**Atualização:** 02/12/2026

**Responsável:** Felipe Moreira (@Bipelipe)

**Issue:** [#37](https://github.com/AI-Lab-G5/CarbonTrace/issues/37)

**Situação:** validações locais e verificações públicas parciais executadas;
aceite público final de J1–J4 pendente.

## Escopo e versões

Este relatório reúne as evidências do CP3. As entregas adicionais do CP4
continuam acompanhadas na issue #50.

| Referência | Revisão / evidência |
| --- | --- |
| Código da candidata com CI aprovado | `55c1c24` |
| FinOps e dez capturas versionadas | `208cc13` |
| PR de integração | [#61](https://github.com/AI-Lab-G5/CarbonTrace/pull/61) |
| CI da candidata | [46832174732](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/46832174732) |
| Produção observada na coleta | `1ccce08` |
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
| Pytest completo do backend | 591 aprovados, 1 aviso |
| ESLint do frontend | Aprovado |
| Vitest | 74 aprovados |
| Testes de decimais com Node | 2 aprovados |
| TypeScript e build Vite | Aprovados |
| Auditoria npm após atualização | Zero vulnerabilidades reportadas |
| Gitleaks e deny-all no CI de referência | Aprovados |
| Roteiro integrado J4 no emulador | Concluído sem falhas na última execução |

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

## Saúde, falha e recuperação

Com o emulador desligado:

- `/healthz`: HTTP 200 em aproximadamente 0,014 s.
- `/readyz`: HTTP 503 em aproximadamente 0,126 s.
- Resposta de indisponibilidade genérica, sem detalhes internos.

Após restaurar o emulador e o seed, `/readyz` voltou a HTTP 200 sem
reiniciar o backend. A consulta bem-sucedida levou aproximadamente
0,018 s; esse valor não mede o tempo total de recuperação.

A correção limita a consulta do Firestore a 3 segundos e desabilita
as tentativas automáticas nessa sonda. Sua publicação está vinculada
ao PR #61.

Logs JSON públicos foram conferidos com gravidade, requestId, rota,
status, latência e tenantId, sem tokens ou corpos de requisição.

## Monitoramento, custos e cold start

- UptimeRobot ativo em `/readyz`, intervalo de 5 minutos.
- Notificação de teste enviada e recebida por e-mail em 02/12/2026.
- Evidências de Spark, ausência de faturamento vinculado, Render Free,
  ausência de cartão e cobranças do mês em US$ 0:
  [FinOps](finops/README.md).
- Cold start de uma versão anterior: 21,10 segundos, sem erro e sem
  tentativa manual. A medição deve ser repetida na candidata publicada.

O monitor de disponibilidade e os logs são adaptações do Plano Custo Zero.
Não representam alertas Cloud Monitoring de 5xx e p95.

## Falhas encontradas e tratamento

| Ocorrência | Tratamento / situação |
| --- | --- |
| `/readyz` aguardava mais de 15 segundos durante falha | Corrigido e retestado localmente; publicação pendente |
| Frontend do Compose retornou 502, com backend saudável | Interface validada por Vite local; causa da configuração do proxy do container ainda requer triagem |
| Preview exibe homologação indisponível | Pendente de alinhamento arquitetural; preview funcional não aprovado |

Não se declara ausência global de bugs na candidata apenas com base
no inventário de uma versão anterior.

## Pendências para o aceite final da #37

- Revisão e integração do PR #61, publicação da versão aprovada e
  registro dos novos SHAs e smokes.
- Smoke público completo de login → unidade/fontes → consumo →
  cálculo → dashboard, com recarga e entrada inválida.
- Conferência curta do J4 público e novo cold start cronometrado.
- Preview funcional com login/CORS conferidos, conforme solução
  compatível com o Plano Custo Zero.
- Evidência formal de aprovação das exceções pelo professor,
  vinculada em #33/#34.
- Atualização da matriz de rastreabilidade e conferência final pelo PO.

As pendências não são contabilizadas como testes aprovados ou como
aceite do CP3.
