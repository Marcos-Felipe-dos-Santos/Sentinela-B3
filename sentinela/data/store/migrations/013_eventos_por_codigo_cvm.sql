-- `eventos_societarios` com o código CVM na chave (F4-C29, BUG-4-41; decisão do Marcos de
-- 03/12/2026): o mesmo JSON de evento declarado por dois códigos CVM da mesma raiz fica uma vez
-- por código, e a declaração do próprio emissor não some quando outro código grava primeiro.
-- A tabela é refeita (o SQLite não troca a chave primária) com as mesmas colunas, o mesmo
-- índice e os gatilhos de só inserção; as linhas existentes são copiadas sem mudança.
DROP TRIGGER eventos_societarios_sem_update;
DROP TRIGGER eventos_societarios_sem_delete;
DROP TRIGGER eventos_societarios_sem_sobrescrita;
DROP INDEX idx_eventos_societarios_isin;

CREATE TABLE eventos_societarios_013 (
    emissor TEXT NOT NULL,
    linha_sha256 TEXT NOT NULL,
    cd_cvm TEXT NOT NULL,
    rotulo TEXT NOT NULL,
    isin TEXT,
    ativo_emitido TEXT,
    data_com TEXT,
    aprovacao TEXT,
    fator_declarado TEXT,
    fator REAL CHECK (fator IS NULL OR fator > 0),
    motivo_sem_fator TEXT,
    linha_json TEXT NOT NULL,
    fonte TEXT NOT NULL,
    coleta TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    PRIMARY KEY (emissor, cd_cvm, linha_sha256),
    CHECK ((fator IS NULL) <> (motivo_sem_fator IS NULL))
);

INSERT INTO eventos_societarios_013 (
    emissor, linha_sha256, cd_cvm, rotulo, isin, ativo_emitido, data_com, aprovacao,
    fator_declarado, fator, motivo_sem_fator, linha_json, fonte, coleta, hash_sha256
)
SELECT
    emissor, linha_sha256, cd_cvm, rotulo, isin, ativo_emitido, data_com, aprovacao,
    fator_declarado, fator, motivo_sem_fator, linha_json, fonte, coleta, hash_sha256
FROM eventos_societarios;

DROP TABLE eventos_societarios;
ALTER TABLE eventos_societarios_013 RENAME TO eventos_societarios;

CREATE INDEX idx_eventos_societarios_isin ON eventos_societarios (isin, data_com);

CREATE TRIGGER eventos_societarios_sem_update BEFORE UPDATE ON eventos_societarios
BEGIN SELECT RAISE(ABORT, 'eventos_societarios é só de inserção'); END;
CREATE TRIGGER eventos_societarios_sem_delete BEFORE DELETE ON eventos_societarios
BEGIN SELECT RAISE(ABORT, 'eventos_societarios é só de inserção'); END;
CREATE TRIGGER eventos_societarios_sem_sobrescrita BEFORE INSERT ON eventos_societarios
WHEN EXISTS (
    SELECT 1 FROM eventos_societarios WHERE emissor = NEW.emissor
    AND cd_cvm = NEW.cd_cvm AND linha_sha256 = NEW.linha_sha256
)
BEGIN SELECT RAISE(ABORT, 'eventos_societarios é só de inserção'); END;
