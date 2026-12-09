"""BUG-4-76: a CLI operacional precisa recusar uma saída versionável."""

import subprocess

import pytest

from sentinela import cli


def test_cli_recusa_saida_versionavel_no_repositorio(tmp_path, monkeypatch, capsys):
    raiz = tmp_path / "repo"
    raiz.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=raiz, check=True)
    (raiz / ".gitignore").write_text("/outputs/\n", encoding="utf-8")
    monkeypatch.setattr(cli, "RAIZ_REPO", raiz)
    monkeypatch.setattr(cli, "_risco", lambda _args: 0)
    with pytest.raises(SystemExit) as erro:
        cli.main(["risco", "--saida", str(raiz / "docs")])
    assert erro.value.code == 2
    assert "ignorada pelo Git" in capsys.readouterr().err
    assert cli.main(["risco", "--saida", str(raiz / "outputs" / "subpasta")]) == 0
    assert cli.main(["risco", "--saida", str(tmp_path / "externa")]) == 0
