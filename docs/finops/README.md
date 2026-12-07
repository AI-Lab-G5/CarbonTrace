# FinOps — CarbonTrace em custo zero

**Data da conferência:** 02/12/2026

**Responsável:** Felipe Moreira (@Bipelipe)

**Issue:** [#37 — DevOps e QA do CP3](https://github.com/AI-Lab-G5/CarbonTrace/issues/37)

## Ambiente conferido

- Firebase: projeto `carbontrace-c6fd6`, plano Spark.
- Frontend: https://carbontrace-c6fd6.web.app
- API: https://carbontrace-api-tyn2.onrender.com
- Render: workspace Hobby, com um único serviço Docker no plano Free.
- SHA observado na captura do Render: `1ccce08`.
- Monitoramento: UptimeRobot em `/readyz`, com verificações a cada 5 minutos.

## Evidências de planos e faturamento

| Verificação | Resultado observado | Evidência |
| --- | --- | --- |
| Firebase | Plano Spark | [Plano](evidencias/2026-12-02_firebase-spark.png) |
| Google Cloud | Projeto sem conta de faturamento vinculada | [Faturamento](evidencias/2026-12-02_gcp-sem-faturamento.png) |
| Workspace Render | Hobby, sem cartão cadastrado | [Plano e pagamento](evidencias/2026-12-02_render-hobby-sem-cartao.png) |
| Serviço da API | Docker, Free, US$ 0/mês e Live | [Instância](evidencias/2026-12-02_render-api-free.png) |
| Cobranças do Render | US$ 0,00 acumulado em dezembro até a coleta | [Cobranças](evidencias/2026-12-02_render-cobranças.png) |

A operação observada permanece no Plano Custo Zero. O valor do Render
é o acumulado do mês até a coleta; não representa uma auditoria de todo
o histórico de meses anteriores.

## Consumo observado

### Firestore

Período exibido: últimos 30 dias, de 02/11 a 02/12/2026.

| Operação | Total exibido |
| --- | ---: |
| Leituras | Aproximadamente 2,5 mil |
| Gravações | 11 |
| Exclusões | 120 |

[Evidência do Firestore](evidencias/2026-12-02_firestore-uso-30-dias.png).

Os valores são acumulados do período e incluem uso do console.
Não devem ser comparados diretamente com uma cota diária.
A captura não apresenta o armazenamento utilizado.

### Render

| Recurso | Consumo / limite exibido |
| --- | --- |
| Horas de instâncias gratuitas | 18,03 / 750 horas |
| Tráfego | 2 MB / 5 GB |
| Minutos de pipeline | 0 / 500 minutos |
| Serviços no workspace | 1 |

[Evidência das cotas](evidencias/2026-12-02_render-cotas.png).

A capacidade de serviços exibida pelo painel não altera a decisão
do projeto de manter uma única API gratuita.

## Contenção e contingência

- Manter Firebase Spark, workspace Hobby e API Free, sem cadastrar cartão
  ou vincular faturamento ao projeto.
- Executar seeds grandes, suítes completas e carga apenas nos emuladores.
- Usar paginação e snapshots prontos para reduzir leituras na nuvem.
- Evitar deploys desnecessários e acompanhar horas, tráfego e minutos de build.
- Em aproximação de limite, interromper atividades não essenciais e
  priorizar validações locais, sem upgrade automático de plano.
- Preparar a API antes da demo e documentar o cold start do Render.
  O aquecimento não substitui o teste de retomada após inatividade.

## Monitoramento e notificação

O monitor está ativo em:

https://carbontrace-api-tyn2.onrender.com/readyz

- Estado observado: Up.
- Intervalo: 5 minutos.
- Teste de notificação enviado e recebido por e-mail em 02/12/2026.

Evidências:

- [Monitor ativo](evidencias/2026-12-02_uptimerobot-readyz.png)
- [Disparo do teste](evidencias/2026-12-02_uptime-teste-enviado.png)
- [E-mail recebido](evidencias/2026-12-02_uptimerobot-email-recebido.png)

O e-mail documentado é uma notificação de teste. Não constitui registro
de um incidente real.

## Adaptações e pendências

A arquitetura utiliza Hosting/Auth/Firestore no Spark e uma API no
Render Free. Credenciais protegidas, logs do Render e UptimeRobot são
as adaptações adotadas para os serviços do guia geral.

WIF, Secret Manager, Artifact Registry e alertas de 5xx/p95 do
Cloud Monitoring não são declarados como implementados.

Referências:

- [ADR-011](../arquitetura/decisoes_adrs/0011-plano-custo-zero-e-render.md)
- [Observabilidade](../operacao/observabilidade.md)
- [Runbook de rollback](../runbook-rollback.md)

O preview do PR #66 foi validado no canal `homolog`, compartilhando
o projeto Firebase e a API existentes, conforme proposta de Luis.
CORS, novo login, cadastro, consumo e dashboard foram conferidos.
A implementação está em revisão no PR #66. Os resultados constam do
[relatório do CP3](../relatorio-testes-v1.md).

Permanecem pendentes:

- Vincular a evidência formal de aprovação das exceções pelo professor
  nas issues #33/#34, conforme registrado no ADR-011.
- Consolidar estas evidências na rastreabilidade e no relatório do CP3.

## Histórico

- **14/10/2026:** Plano Custo Zero definido como referência.
- **02/11/2026:** encerramento da conta de faturamento anterior,
  com gastos registrados em R$ 0.
  [Evidência histórica](evidencias/2026-11-02_conta-faturamento-encerrada.png).
- **02/12/2026:** conferência atual de Spark, faturamento, Render,
  cotas e monitoramento. Os registros desta data são retestes atuais,
  sem retroagir sua execução ao checkpoint de novembro.

## Auditoria formal CP4 — issue #50

**Consolidação documental:** 05/12/2026. **Data de observação dos painéis:** 02/12/2026. Não houve nova consulta autenticada de faturamento nesta rodada; os prints acima conservam suas datas. Responsável pelo registro: Felipe Moreira; confirmação operacional atual pelo titular da conta antes do fechamento.

**Escopo:** um projeto Firebase Spark (dois sites Hosting no mesmo projeto, Auth e Firestore) e um serviço Render Free em workspace Hobby. Endereço principal atual: https://carbontrace-g5.web.app; o endereço original permanece publicado. O preview compartilha o projeto e a API e deve usar somente dados/contas de teste dedicados.

**Custo observado:** US$ 0,00 no Render, acumulado de dezembro até 02/12. Firebase Spark sem conta de faturamento vinculada, conforme painel GCP. A evidência sustenta custo zero no recorte observado, não auditoria de todos os meses nem previsão garantida de consumo futuro.

### Top 3 indicadores comparáveis de cota

Ranking pelo percentual consumido entre os três indicadores Render com consumo e limite na mesma janela mensal exibida. Não é um ranking financeiro nem de todas as cotas Firebase.

| Ordem | Recurso | Consumo/limite observado em 02/12 | Ocupação aproximada | Contenção |
| --- | --- | --- | --- | --- |
| 1 | Horas gratuitas de instância Render | 18,03 / 750 h | 2,404% | Uma API; não criar serviço extra nem adicionar rotinas para mantê-la acordada sem necessidade |
| 2 | Tráfego Render | 2 MB / 5 GB | 0,04% (unidades decimais) | Paginação, reuso de snapshots e carga somente local |
| 3 | Minutos de pipeline Render | 0 / 500 min | 0% | Evitar builds redundantes e manter deploy controlado pelo CI |

Firestore teve aproximadamente 2,5 mil leituras, 11 gravações e 120 exclusões em 30 dias. A captura não permite inferir o pico diário ou a ocupação da cota diária. Armazenamento e tráfego Hosting não estão quantificados nessa evidência; os dois sites e o preview compartilham as cotas do projeto. Consultar esses indicadores antes de ampliar tráfego ou dados.

### Procedimento de contenção e contingência

1. Conferir painéis antes de demo e após mudanças de uso, mantendo evidência datada. Ao alcançar 80% de uma cota comparável, suspender cargas/validações de nuvem não essenciais e investigar origem; esse limiar é um procedimento da equipe, não um alerta já configurado no provedor.
2. Perto de esgotamento ou indisponibilidade, preservar os dados e a versão publicada, interromper novas coletas de teste e usar demonstração local em emuladores. Esperar renovação da cota aplicável; não contratar upgrade automaticamente.
3. Para erro de versão, seguir rollback dos dois sites e da API, com backup privado prévio e smoke de SHA. Não confundir rollback de código com restauração de banco.
4. UptimeRobot verifica `/readyz` a cada cinco minutos; o teste de e-mail de 02/12 foi recebido. Não é teste de incidente real. Para medir cold start, coordenar pausa temporária desse monitor e reativá-lo ao fim.
5. O preview `homolog` tem expiração; conferir validade e origem CORS antes da apresentação. Reutilizar a infraestrutura não cria isolamento de dados entre ambientes: usar tenant e conta de teste dedicados.

As referências antigas a PR #66 em revisão são históricas: o preview compartilhado já teve validação funcional registrada. A aprovação das adaptações foi informada por Felipe como confirmada por Thomas; anexar a referência formal do professor ao ADR-011 sem inventar aprovação documental. A execução real da CA-05 foi realizada individualmente por Felipe em 07/12: backup privado de 97 documentos, rollback em 194 s e retorno em 109 s, com smokes aprovados. Validação de Luís e documentação do alinhamento Spark permanecem pendentes no [runbook](../runbook-rollback.md).
