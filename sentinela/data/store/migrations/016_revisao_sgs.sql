CREATE TABLE sgs_janelas (
    serie INTEGER NOT NULL,
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    fonte TEXT NOT NULL,
    coleta TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    PRIMARY KEY (serie, inicio, fim, coleta)
);

CREATE TABLE sgs_revisoes (
    serie INTEGER NOT NULL,
    mes TEXT NOT NULL,
    coleta TEXT NOT NULL,
    PRIMARY KEY (serie, mes)
);
