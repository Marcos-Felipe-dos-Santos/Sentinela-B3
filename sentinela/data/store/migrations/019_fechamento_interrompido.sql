-- SQLite exige reconstruir a tabela para ampliar o CHECK de estado.
CREATE TABLE fechamentos_novo (
    dia TEXT NOT NULL PRIMARY KEY,
    estado TEXT NOT NULL CHECK (
        estado IN ('iniciado', 'concluido', 'concluido_com_falhas', 'falhou', 'nao_executado', 'interrompido')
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

INSERT INTO fechamentos_novo (
    dia, estado, as_of, inicio, fim, janela, retroativo, no_prazo, versao_codigo,
    contagens_json, saude_json
)
SELECT dia, estado, as_of, inicio, fim, janela, retroativo, no_prazo, versao_codigo,
       contagens_json, saude_json
FROM fechamentos;
DROP TABLE fechamentos;
ALTER TABLE fechamentos_novo RENAME TO fechamentos;

-- O incidente sobrevive a uma nova queda antes da gravação do digest.
CREATE TABLE fechamento_interrupcoes (
    dia TEXT NOT NULL PRIMARY KEY,
    detectado_em TEXT NOT NULL
);
