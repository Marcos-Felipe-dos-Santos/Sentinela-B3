-- Estado do fechamento diário (F4-2; ficha docs/metodologia/fechamento.md, aprovada pelo Marcos
-- em 07/12/2026). Uma linha por dia civil D: a reexecução do mesmo D atualiza a linha (o estado
-- do job não é registro imutável; os resultados ficam em `resultados_analise`). O dia perdido
-- inteiro fica como `nao_executado`. `no_prazo` marca, sem nunca voltar a 0, que D teve um
-- fechamento não retroativo concluído (no próprio dia): só ele conta no gate dos 10 pregões
-- (decisão de 07/12/2026). A tentativa barrada pela trava fica em `fechamento_tentativas`,
-- só de inserção.
CREATE TABLE fechamentos (
    dia TEXT NOT NULL PRIMARY KEY,
    estado TEXT NOT NULL CHECK (
        estado IN ('iniciado', 'concluido', 'concluido_com_falhas', 'falhou', 'nao_executado')
    ),
    as_of TEXT,
    inicio TEXT,
    fim TEXT,
    janela TEXT CHECK (janela IS NULL OR janela IN ('dentro', 'fora')),
    retroativo INTEGER NOT NULL DEFAULT 0 CHECK (retroativo IN (0, 1)),
    no_prazo INTEGER NOT NULL DEFAULT 0 CHECK (no_prazo IN (0, 1)),
    versao_codigo TEXT,
    contagens_json TEXT NOT NULL DEFAULT '{}',
    saude_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE fechamento_tentativas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dia TEXT NOT NULL,
    instante TEXT NOT NULL,
    motivo TEXT NOT NULL
);

CREATE TRIGGER fechamento_tentativas_sem_update BEFORE UPDATE ON fechamento_tentativas
BEGIN SELECT RAISE(ABORT, 'fechamento_tentativas é só de inserção'); END;

CREATE TRIGGER fechamento_tentativas_sem_delete BEFORE DELETE ON fechamento_tentativas
BEGIN SELECT RAISE(ABORT, 'fechamento_tentativas é só de inserção'); END;
