-- Preserva os checkpoints de todos os ciclos sem alterar o histórico de coletas.
CREATE TABLE proventos_fila (
    cd_cvm INTEGER PRIMARY KEY,
    tentativas INTEGER NOT NULL DEFAULT 0 CHECK (tentativas >= 0),
    emissor TEXT,
    coleta TEXT,
    ultima_tentativa TEXT, -- Os ciclos antigos guardavam contagem, sem instante por tentativa.
    CHECK ((emissor IS NULL) = (coleta IS NULL)),
    FOREIGN KEY (emissor, coleta) REFERENCES proventos_coletas (emissor, coleta) DEFERRABLE INITIALLY DEFERRED
);

WITH historico AS (
    SELECT cd_cvm, emissor, coleta,
           SUM(tentativas) OVER (PARTITION BY cd_cvm) AS total,
           ROW_NUMBER() OVER (
               PARTITION BY cd_cvm ORDER BY julianday(coleta) DESC, segunda DESC
           ) AS ordem
    FROM proventos_ciclo_emissores
)
INSERT INTO proventos_fila (cd_cvm, tentativas, emissor, coleta)
SELECT cd_cvm, total, emissor, coleta FROM historico WHERE ordem = 1;
