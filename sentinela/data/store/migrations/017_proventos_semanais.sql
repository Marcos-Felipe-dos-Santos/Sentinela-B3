CREATE TABLE proventos_ciclos (
    segunda TEXT PRIMARY KEY,
    origem TEXT NOT NULL,
    iniciado TEXT NOT NULL,
    concluido TEXT
);

CREATE TABLE proventos_ciclo_emissores (
    segunda TEXT NOT NULL REFERENCES proventos_ciclos (segunda),
    cd_cvm INTEGER NOT NULL,
    tentativas INTEGER NOT NULL DEFAULT 0,
    emissor TEXT,
    coleta TEXT,
    PRIMARY KEY (segunda, cd_cvm),
    FOREIGN KEY (emissor, coleta) REFERENCES proventos_coletas (emissor, coleta) DEFERRABLE INITIALLY DEFERRED
);
