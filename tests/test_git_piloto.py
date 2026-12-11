"""Contrato da consulta Git de proveniência do piloto, em repositório temporário."""

import subprocess
from pathlib import Path

import pytest

from sentinela.services import fechamento


def test_git_piloto_usa_o_repositorio_do_registro_e_propaga_falha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raiz = tmp_path / "repo"
    raiz.mkdir()
    subprocess.run(["git", "init", "-q", str(raiz)], check=True)
    registro = raiz / "docs" / "loop" / "auditorias" / "piloto.json"
    monkeypatch.setattr(fechamento, "REGISTRO_PILOTO", registro)
    monkeypatch.chdir(tmp_path)

    assert fechamento._git_piloto("rev-parse", "--show-toplevel") == raiz.as_posix()
    with pytest.raises(subprocess.CalledProcessError) as erro:
        fechamento._git_piloto("rev-parse", "--verify", "HEAD")
    assert erro.value.stderr
