# Ensaio de falha controlada — CA-02

**Estado:** executado no [PR #72](https://github.com/AI-Lab-G5/CarbonTrace/pull/72), fechado sem merge. [Run com a falha esperada e deploy bloqueado](https://github.com/AI-Lab-G5/CarbonTrace/actions/runs/47739023586). Não criar o teste quebrado na branch DevOps nem integrar o PR de prova.

Depois de publicar o candidato DevOps com os gates da issue #50, abra um worktree separado:

```bash
git fetch origin
git worktree add -b qa/prova-bloqueio-50 ../CarbonTrace-prova-50 origin/DevOps
cd ../CarbonTrace-prova-50
python3 - <<'PY'
from pathlib import Path
Path('backend/tests/test_prova_bloqueio_ci.py').write_text(
    'def test_falha_controlada_ca02():\n'
    '    raise AssertionError("CA-02: falha deliberada; nao integrar este PR")\n',
    encoding='utf-8',
)
PY
git add backend/tests/test_prova_bloqueio_ci.py
git commit -m "test: prova deliberada de bloqueio CA-02 - nao integrar"
git push -u origin qa/prova-bloqueio-50
```

Abra um **PR draft de `qa/prova-bloqueio-50` para `DevOps`**, título `test: prova de bloqueio CA-02 — NÃO INTEGRAR`. A base DevOps evita misturar o ensaio à candidata de entrega para dev. Confirme que o workflow do PR usa o commit deliberadamente falho.

Registre no relatório e na issue:

- Link do PR e do run; SHA do head de teste e SHA da base.
- Job `test-backend` falha pela assertiva identificada, não por credencial ou erro de instalação.
- JUnit e cobertura enviados mesmo com falha.
- Job Hosting fica `skipped` por depender do job que falhou; nenhum deploy de preview ocorre nesse run.
- Render não publica em nenhum PR por sua condição de evento. Seu estado `skipped` não é evidência isolada do gate; conferir também `needs: security-audit` e demais checks nos dois jobs de deploy.
- Proteção da branch: conferir que o merge exige os checks acordados. Não remover proteções para executar o ensaio.

Após capturar a evidência, **feche o PR sem merge**. Não aprove nem integre o teste quebrado. Um PR só de falha não prova que uma vulnerabilidade real foi detectada: a ligação de `security-audit` aos deploys e os logs das auditorias devem ser revisados separadamente.

Resultado registrado: Ruff aprovado, pytest com 1 falha proposital e 593 aprovados, JUnit e XML enviados (artefato 16025211015), Hosting skipped. O ensaio não alterou a DevOps. Use as instruções acima somente para repetir uma prova nova; o PR original já foi encerrado.
