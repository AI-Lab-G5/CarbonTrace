# ADR-013 — Exportação de snapshots em CSV e PDF

**Status:** Aceito · **Data:** 2026-11-30 · **Autor:** Backend

Decisão tomada para o CA-05 da issue #48 (Jornada 5, Checkpoint 4).

## Contexto

O CA-05 pede relatório exportável em CSV e PDF com os mesmos números do
dashboard. O risco é óbvio: três saídas (tela, CSV, PDF) calculadas por três
caminhos acabam discordando — e um relatório exportado em junho sobre janeiro
mostraria números de junho, se lesse o dado vivo.

## Decisão

**1. Tudo sai do snapshot gravado, nunca do lançamento vivo.**
O snapshot passa a guardar, em `snapshots/{id}/itens/{consumo_id}`, cada
lançamento como estava na geração: revisão, status, quantidade informada e
convertida, fator (valor, versão, status, referência) e autoria. Cancelados
entram marcados, fora dos totais. O documento do snapshot congela a empresa,
as versões de fator usadas e `tem_fator_preliminar`.

**2. Uma regra, um lugar.** A elegibilidade para a mediana
(`linha_elegivel`) mora no serviço e é usada pela rota `/comparacao` e pelo
PDF. Um teste de regressão confere o mesmo cenário nas três saídas.

**3. CSV:** uma tabela só, com coluna `secao` (`snapshot`, `regiao`, `escopo`,
`unidade`, `item`). RFC 4180 — vírgula, ponto decimal, CRLF, UTF-8 —, números
exatamente como a API devolve. Quem abre no Excel em português importa por
"Dados > De Texto/CSV" escolhendo ponto como separador decimal.

**4. PDF:** fpdf2 (puro Python, sem dependência de sistema no Cloud Run). Traz
cabeçalho com impressão digital, totais, unidades com pendências, comparação,
lançamentos, metodologia, aviso de fator preliminar e aviso de que **não é
certificação**. Fonte embutida só cobre Latin-1: caractere fora dela vira `?`
em vez de derrubar a geração.

**5. Determinismo.** Ordem explícita em tudo; data de criação do PDF = data do
snapshot. Exportar de novo muda só `exportado_em`.

## Consequências

**A favor.** Relatório reproduzível e auditável: o mesmo snapshot gera sempre
o mesmo conteúdo, e a impressão digital no rodapé liga o papel ao registro.

**Contra.** O snapshot cresce (um documento por lançamento). A impressão
digital passa a cobrir (lançamento, revisão, status): uma correção que não
muda o total ainda gera versão nova — o que é desejado, mas significa que a
primeira geração após o deploy cria `v002` mesmo sem dado novo.

## Alternativas descartadas

**Gerar a partir do dado vivo.** Rápido, mas o relatório deixaria de ser o
retrato publicado. **HTML→PDF (wkhtmltopdf/WeasyPrint).** Layout mais rico,
mas exige binários de sistema na imagem. **Vários CSVs num ZIP.** Mais
"limpo", mas pior de abrir para quem não é técnico.
