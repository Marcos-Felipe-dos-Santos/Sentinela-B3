# Interface local (Fase 7)

Telas em FastAPI + HTMX (`sentinela/web/`) sobre a leitura dos fechamentos (`sentinela/api/`). Só
atendem em `127.0.0.1`. O Streamlit (`app.py`) continua como está até a interface ser aprovada com
dados reais.

## Ligar no banco real, depois do piloto

As telas leem o formato que o fechamento já grava: não há conversão nem carga. Na pasta do projeto,
com o código da interface já junto e a venv ativa:

1. Instalar as dependências novas: `pip install -r requirements.txt`.
2. Conferir numa cópia do banco, sem fechamento em andamento:
   `python -m sentinela.web --conferir --banco <cópia do banco> --saida outputs`.
   O comando abre todas as telas de todos os dias, não grava nada e não mostra a carteira. `FALHA` é
   tela que não abre; `FALTA` é dado que ainda não foi gravado.
3. Subir as telas: `python -m sentinela.web` e abrir `http://127.0.0.1:8000`. Sem opções, usa o
   `sentinela_store.db` e a pasta `outputs` do diretório corrente.
4. Na carteira, clicar em «Calcular com a carteira atual». É o mesmo cálculo de
   `python -m sentinela.cli risco`, gravado em `outputs/risco/relatorio-<D>.json`.
5. Num ativo, clicar em «Analisar agora», que consulta as fontes na internet.

## O que grava

| Ação | Onde grava |
|---|---|
| Abrir qualquer tela | nada |
| Registrar entrada, registrar saída, remover | `carteira_real`, no banco dado |
| Calcular o risco | `<saida>/risco/relatorio-<D>.json` |
| Analisar agora | só a pasta própria, `~/.cache/sentinela-b3/sob-demanda` |

## Limites conhecidos

- O fechamento ainda não grava os avisos dos motores; a página do ativo diz isso.
- FII fica sem volatilidade, maior queda, correlação e juros até a carga dos eventos de cota e do
  IFIX (ficha `docs/metodologia/risco.md`). Uma carteira com FII fica sem essas medidas no total.

## Dados fictícios

`python -m scripts.exemplo_interface <pasta nova> [--sem-fii]` cria um banco de exemplo e mostra o
comando para abrir as telas com ele.
