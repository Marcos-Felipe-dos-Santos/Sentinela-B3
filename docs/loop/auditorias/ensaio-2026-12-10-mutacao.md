# Evidência de mutação do ensaio de 10/12/2026

- **Commit exercitado** `bd597c9c9fffac8821cff6f1bdd355a164420272`.
- **Arquivo alvo** `sentinela/services/fechamento.py`, blob
  `26c1c3a362b021776cb6b1e7c9cc2cdbdea25a07`.
- **Artefatos originais** no cache do executor, em
  `~/.cache/sentinela-testes-codex/`. Ambos os logs apontam para
  `mutacao-saude.pDkSkV/mutants` como raiz do pytest.
- **Correspondência com o SHA.** A comparação dos 894 caminhos da árvore Git
  com a cópia preservada encontrou 889 blobs idênticos, quatro links de skills
  ausentes e um `pyproject.toml` adaptado para a mutação. As ASTs das funções
  originais no arquivo instrumentado coincidem com as do blob alvo após
  restaurar os nomes das funções. Os códigos de saída em
  `mutants/sentinela/services/fechamento.py.meta` corroboram as contagens
  das seções finais dos logs.

| Saída original | SHA-256 | Seleção concluída |
| --- | --- | --- |
| `saude-mutmut-final.txt` | `f5dfbb5acc8b509a3ec1b540945f5a76844ba552f730b7473620d099b0997cd8` | `coletar_e_medir`: 169 mortos, 16 sobreviventes, 185 executados, 91,35% mortos |
| `saude-mutmut-fontes.txt` | `b73fdf45542fc7e172ee2fe1b60c9a689d69f54c7b81b9fd6e2b31d5aedc3906` | `fontes_padrao`: dois mutantes selecionados, ambos mortos |

Os mutantes `x_fontes_padrao__mutmut_367` (proventos do universo) e
`x_fontes_padrao__mutmut_450` (fontes CVM) trocam `medir_pela_coleta=True`
por `False` em seus respectivos construtores. Ambos têm código de saída 1
na execução do pytest e aparecem como mortos na saída do mutmut. O progresso
cumulativo da segunda rodada ficou em 171 mortos e 16 sobreviventes de 187
executados. Os 2306 mutantes exibidos no denominador de progresso são o
inventário gerado para o arquivo.

## Reprodução

Em uma cópia isolada de `bd597c9`, mantenha o `[tool.mutmut]` do commit,
acrescente `logging_config.py` a `also_copy` e aplique as opções da cópia
original recuperada:

```toml
only_mutate = ["sentinela/services/fechamento.py"]
debug = true
pytest_add_cli_args_test_selection = [
    "tests/test_fechamento.py",
    "tests/regressao/test_bug_4_87_saude_coleta_cvm.py",
    "tests/regressao/test_bug_4_88_saude_proventos_universo.py",
]
```

Com o Python do ambiente do projeto no PATH, a linha de comando abaixo
reconstrói a seleção pelo log e pelos metadados. Os logs preservam a chamada
do pytest e os resultados do mutmut, sem a invocação literal do comando pai.
O ambiente local tem Python 3.13.15 e mutmut 3.8.0.

```bash
cache="$HOME/.cache/sentinela-testes-codex"
TMPDIR="$cache" python -m mutmut run --max-children 2 \
  'sentinela.services.fechamento.x_coletar_e_medir__mutmut_*'
TMPDIR="$cache" python -m mutmut run --max-children 2 \
  'sentinela.services.fechamento.x_fontes_padrao__mutmut_367' \
  'sentinela.services.fechamento.x_fontes_padrao__mutmut_450'
python -m mutmut export-cicd-stats
```

A recuperação dos logs e a validação da cópia e do arquivo instrumentado
confirmaram a rodada original. A mutação não precisou ser reexecutada.
