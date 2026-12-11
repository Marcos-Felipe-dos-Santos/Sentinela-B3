# Incidentes operacionais pré-piloto de 11/12/2026

A base da intervenção em `v2/fase-4` foi `de6084a927765eb25dd75cda1795594b68b8cf20`, com árvore limpa e o aceite da R2 no próprio HEAD. O parecer independente cobre código até `4ca360aaccc4c5cb1157c2efeabb2782e509f964`. A execução automática de 11/12, informada pelo mantenedor, levou 2h58min52s, analisou 762 ativos e terminou como `concluido_com_falhas`. A causa da ausência do fechamento persistido de 07/12 segue indeterminada.

| Mudança | Requisito de referência | Reprodução antes da mudança | Validação depois |
| --- | --- | --- | --- |
| SGS 12 e 432 | Ficha de fechamento §2 e §9, decisão de corte macro de 09/12, BUG-4-89 e limite de dez anos por requisição diária do BCB | O SGS 12 lança erro na primeira resposta 502 e deixa de chegar ao 200 simulado. `outputs/pre-piloto/sgs-antes.txt` | `outputs/pre-piloto/sgs-depois.txt`, 151 aprovados, incluindo cobertura e tolerâncias existentes |
| Proventos do universo | Ficha de fechamento §2, BUG-4-88 e pedido de recuperação pelo ciclo de segunda a domingo | Fechar na terça após uma segunda sem execução deixa a fonte sem sucesso mesmo com o retorno sintético disponível. `outputs/pre-piloto/operacao-antes.txt` | `outputs/pre-piloto/proventos-depois.txt`, 192 aprovados, incluindo as regressões do BUG-4-88 |
| Instrumentação | Ficha de fechamento §3, §4 e requisito de tempos monotônicos do pedido pré-piloto | O teste chegou à comparação das linhas gravadas e falhou por ausência de `contagens["tempos"]`. `outputs/pre-piloto/operacao-antes.txt` | `outputs/pre-piloto/tempos-depois.txt`, 146 aprovados. O teste determinístico complementar verifica duração, agregados e persistência em `gate-complementar.txt` |

## Coleta e saúde

O SGS consulta 30 dias corridos até o corte de cada série. Para a meta Selic, a cobertura considera as datas anteriores a D. O CDI usa a disponibilização interbancária e mantém a tolerância de dois dias úteis. A primeira carga do mês revisa o histórico e registra o sucesso em `sgs_revisoes`. As janelas validadas ficam em `sgs_janelas` com URL, hash e hora de aquisição. Há até três tentativas por janela transitória, backoff com jitter e 180 segundos de orçamento para iniciar e limitar requisições por série. O calendário interbancário recente orienta a recuperação automática entre revisões a partir de 2024. Para o CDI anterior a essa data, a revisão usa as observações efetivamente retornadas pelo BCB. [Contrato oficial do SGS para séries diárias](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom)

O ciclo de proventos congela os códigos CVM do índice local disponível na primeira tentativa da semana e guarda caminho, hash e data de geração do índice. O sucesso do emissor é atômico com os registros da carga. Pendências com menos tentativas passam primeiro, com desempate por código CVM. A watchlist reaproveita a carga válida do universo da própria execução. Os registros preservam a hora real de aquisição e os leitores aplicam os cortes já vigentes. O universo usa por padrão 300 requisições e 900 segundos para iniciar novas requisições, configuráveis na CLI com `--proventos-limite-requisicoes` e `--proventos-limite-segundos`. A pausa vigente de dois segundos entre consultas consome cerca de dez minutos a cada 300 requisições e deixa aproximadamente cinco minutos para respostas e processamento antes de adiar o saldo. A duração da requisição em andamento é limitada pelo timeout já usado pelo provedor.

Os tempos são gravados em nanossegundos em `fechamentos.contagens_json`, sob `tempos`. Há tempos por fonte, por fase e quantidade, soma e máximo das chamadas de análise por ativo, incluindo as que falham. O total termina antes da atualização final do estado. Uma execução automática com a versão reavaliada ainda é necessária para medir a distribuição real, identificar o caminho dominante e confirmar a duração na janela operacional.

## Agendador e piloto

A consulta de leitura ao Agendador mostrou gatilhos diários às 08h00 para o fechamento e 12h00 para o backup, ambos em UTC−03 e com `StartWhenAvailable` habilitado. `docs/operacao.md` registra 06h00 e 10h00, respectivamente. Os gatilhos foram preservados. A evidência de leitura está em `outputs/pre-piloto/agendador.txt`.

A base operacional mudou após o alvo da R2. Pela decisão de 09/12/2026, é necessário novo aceite independente sobre o intervalo das correções antes de usar esta versão como referência do piloto. O marco continua pendente e o registro `piloto-bloco2.json` preserva o blob `a988653d5d1bc4f094f0d9d5b2a5b9ad1d0ef7de`.

## Intervalo de código e verificações

- `8ed65153db08494c1179dba8137d442b8fea30a5` instrumenta o fechamento.
- `82439fc18d02eeea6114fba1da71ae27b7b8b1a2` corrige a coleta SGS.
- `03282a64c4c98a689ae82114cf0b44292a694b80` recupera o ciclo de proventos.
- `eb644b5bc238c59dead30e53805a1efc0a80b21a` verifica os tempos com relógio sintético e atualiza a expectativa da migração.
- `0c4d484b1fda789809429b5cc63b808c034628d6` verifica as versões 016 e 017 na criação e migração do banco único.
- `12ffbdc6dc7ea8715fc4eb3737702ac10a9ad168` verifica os orçamentos, a identidade e os limites da fonte.
- `85051b2c53268a4c265fb877340a51928fa71241` verifica a seleção das fontes pela CLI e a saúde independente.

O intervalo de código e testes é `de6084a927765eb25dd75cda1795594b68b8cf20..85051b2c53268a4c265fb877340a51928fa71241`. A suíte completa no WSL passou com 6532 aprovados, 1 skip, 1 xfail e 1 aviso do Pydantic já conhecido. As primeiras rodadas identificaram três listas de versões fixas nos testes de migração, atualizadas para incluir 016 e 017. Os logs estão em `outputs/pre-piloto/suite*.txt`.

O Ruff reproduziu os 154 apontamentos da base, com comparação vazia em `outputs/pre-piloto/ruff-comparacao.txt`. `git diff --check` passou. A verificação do golden teve 4 aprovados e o gerador pulado conforme a configuração. O fixture preservou o blob `35161299ae260e716855c3bba8068fa5b4681baf`. Os comandos e a configuração de mutação estão em `outputs/pre-piloto/comandos.txt` e `outputs/pre-piloto/mutacao-config.toml`.

## Mutação dirigida

O mutmut 3.8.0 executou 688 alvos em cópias isoladas no cache do executor com `--max-children 2`. A seleção abrange os dois módulos novos e mutantes nas linhas alteradas do serviço de fechamento. A rodada ampla inicial foi encerrada depois de gerar resultados para funções fora desse recorte. As complementares repetiram sobreviventes com os testes de orçamento, identidade, ligação da CLI e saúde independente. Cada rodada dirigida concluiu com código de saída 0.

| Alvo | Mortos | Sobreviventes | Outros estados | Equivalentes SQL | Bruto | Ajustado |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| integração de fontes | 136 | 7 | 0 | 0 | 95.10% | 95.10% |
| proventos_semanais | 173 | 51 | 0 | 31 | 77.23% | 89.64% |
| sgs_fechamento | 172 | 52 | 0 | 10 | 76.79% | 80.37% |
| tempos e execução | 95 | 2 | 0 | 0 | 97.94% | 97.94% |

O ajuste exclui 41 variantes sobreviventes que mudam apenas a caixa de palavras-chave ou identificadores SQL sem literais de dados. Os IDs, os comandos, os resultados por mutante e as configurações de cada cópia estão em `outputs/pre-piloto/`. `matriz-mutacao.py` recompõe a tabela a partir desses resultados.
