# Carga local aquecida

`carga.js` executa 20 usuários virtuais durante 60 segundos. Cada iteração lista unidades, cria uma unidade exclusiva, registra 100 kWh e consulta o consumo salvo. Leituras e escritas possuem Trends separados: p95 ≤ 800 ms e ≤ 1500 ms, respectivamente. Todos os checks precisam passar e a taxa de falha HTTP deve ficar abaixo de 1%.

O setup confirma `/healthz` com `emulador=true`, `/readyz` e o tenant autenticado antes das escritas. `preparar.py` cria usuário/tenant exclusivos no Auth Emulator e gera fixture privada. O resultado cobre esse cenário e esse ambiente; não estima capacidade do Render Free nem de toda a aplicação.

Comandos e cuidados estão em [QA](../README.md). No ambiente Cloud da rodada de 05/12/2026, os serviços do Compose usaram imagens oficiais com dependências montadas e portas 18000/18080/19099 por limitação de disco/portas da máquina. Esse override de execução não altera as imagens de produção. Um smoke J4 ocorreu brevemente em paralelo à carga; os limites passaram mesmo com esse tráfego adicional.
