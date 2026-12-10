"""BUG-4-74 (C1): seção presente com cabeçalho inválido impede recuo no Informe Mensal."""

import zipfile

import pytest

from cvm_fii_provider import CVMFIIProvider
from tests.regressao.test_bug_3_49_informe_fii_sem_recuo import (
    CNPJ,
    D,
    _fontes,
)
from tests.regressao.test_bug_3_49_informe_fii_sem_recuo import (
    test_secao_vigente_ilegivel_nao_recua_ao_ano_anterior as verificar_secao,
)


@pytest.mark.parametrize("parte", ["complemento", "geral"])
@pytest.mark.parametrize("consumidor", ["vpa", "dy"])
def test_informe_abstem_com_cabecalho_incompativel(tmp_path, parte, consumidor):
    verificar_secao(tmp_path, parte, b"Titulo;Descricao\noutro;leiaute\n", consumidor)


@pytest.mark.parametrize(
    ("parte", "coluna", "cabecalho"),
    [
        ("complemento", "Versao", "CNPJ_Fundo_Classe;Data_Referencia"),
        ("geral", "Data_Entrega", "CNPJ_Fundo_Classe;Data_Referencia;Versao"),
    ],
)
@pytest.mark.parametrize("metodo", ["obter_dados_fii", "obter_rendimentos_fii"])
def test_informe_presente_sem_coluna_obrigatoria_nao_consulta_ano_anterior(
    tmp_path, monkeypatch, parte, coluna, cabecalho, metodo
):
    arquivos = _fontes(tmp_path, "normal")
    ano = D.year
    atual = next(p for p in arquivos if str(ano) in p.name)
    membro = f"inf_mensal_fii_{parte}_{ano}.csv"
    with zipfile.ZipFile(atual) as arquivo:
        membros = {nome: arquivo.read(nome) for nome in arquivo.namelist()}
    membros[membro] = f"{cabecalho}\n".encode("latin-1")
    with zipfile.ZipFile(atual, "w") as arquivo:
        for nome, conteudo in membros.items():
            arquivo.writestr(nome, conteudo)
    consultas = []
    provedor = CVMFIIProvider(cache_dir=str(tmp_path))

    def baixar(solicitado):
        consultas.append(solicitado)
        return next((p for p in arquivos if str(solicitado) in p.name), atual)

    monkeypatch.setattr(provedor, "baixar_informe", baixar)
    resultado = getattr(provedor, metodo)(CNPJ, as_of=D)
    motivo = resultado["abstencao"]
    assert motivo.startswith(f"Informe Mensal {ano}: seção {parte} presente e ilegível")
    assert motivo.endswith(f"colunas obrigatórias: {coluna})")
    assert consultas == [ano]
