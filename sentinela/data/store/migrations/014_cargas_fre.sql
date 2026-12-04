-- Carga do Formulário de Referência (F4-D12b; ficha F4-D01c, decisão 45, aprovada em 03/12/2026):
-- o índice de entregas do FRE e as linhas do item 3.1 (`informacao_financeira`), de onde vem a
-- conta `f` (Número de Ações, Ex-Tesouraria) das janelas de Graham e Lynch de 2010 a 2019. Só
-- inserção, como a 005.
--
-- `cargas_arquivo` passa a aceitar o tipo 'FRE'. O SQLite não troca um CHECK, então a tabela é
-- refeita com as mesmas colunas e gatilhos; as linhas existentes são copiadas sem mudança.
DROP TRIGGER cargas_arquivo_sem_update;
DROP TRIGGER cargas_arquivo_sem_delete;
DROP TRIGGER cargas_arquivo_sem_sobrescrita;

CREATE TABLE cargas_arquivo_014 (
    hash_sha256 TEXT NOT NULL PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('DFP', 'ITR', 'FCA', 'FII_INFORME', 'FRE')),
    arquivo TEXT NOT NULL,
    fonte TEXT NOT NULL,
    coleta TEXT NOT NULL,
    so_ultima_versao INTEGER NOT NULL CHECK (so_ultima_versao IN (0, 1)),
    resumo_json TEXT NOT NULL
);

INSERT INTO cargas_arquivo_014 (
    hash_sha256, tipo, arquivo, fonte, coleta, so_ultima_versao, resumo_json
)
SELECT hash_sha256, tipo, arquivo, fonte, coleta, so_ultima_versao, resumo_json
FROM cargas_arquivo;

DROP TABLE cargas_arquivo;
ALTER TABLE cargas_arquivo_014 RENAME TO cargas_arquivo;

CREATE TRIGGER cargas_arquivo_sem_update BEFORE UPDATE ON cargas_arquivo
BEGIN SELECT RAISE(ABORT, 'cargas_arquivo é só de inserção'); END;
CREATE TRIGGER cargas_arquivo_sem_delete BEFORE DELETE ON cargas_arquivo
BEGIN SELECT RAISE(ABORT, 'cargas_arquivo é só de inserção'); END;
CREATE TRIGGER cargas_arquivo_sem_sobrescrita BEFORE INSERT ON cargas_arquivo
WHEN EXISTS (SELECT 1 FROM cargas_arquivo WHERE hash_sha256 = NEW.hash_sha256)
BEGIN SELECT RAISE(ABORT, 'cargas_arquivo é só de inserção'); END;

-- Índice de entregas do FRE (fre_cia_aberta_AAAA.csv), com todas as versões que ele lista.
CREATE TABLE fre_entregas (
    cnpj TEXT NOT NULL,
    dt_refer TEXT NOT NULL,
    versao INTEGER NOT NULL,
    cd_cvm TEXT,
    denominacao TEXT,
    categoria TEXT,
    id_documento TEXT,
    dt_receb TEXT NOT NULL,
    link_documento TEXT,
    valores_na_fonte INTEGER NOT NULL CHECK (valores_na_fonte IN (0, 1)),
    fonte TEXT NOT NULL,
    coleta TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    PRIMARY KEY (cnpj, dt_refer, versao)
);

-- Linhas do item 3.1 do FRE (`informacao_financeira`), como o arquivo as traz: a linha inteira
-- em JSON, identificada pelo hash dela. A versão fica como texto, sem conversão.
CREATE TABLE fre_linhas (
    cnpj TEXT NOT NULL,
    dt_refer TEXT NOT NULL,
    versao TEXT NOT NULL,
    linha_sha256 TEXT NOT NULL,
    codigo_conta TEXT NOT NULL,
    linha_json TEXT NOT NULL,
    fonte TEXT NOT NULL,
    coleta TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL,
    PRIMARY KEY (cnpj, dt_refer, versao, linha_sha256)
);

CREATE INDEX idx_fre_entregas_receb ON fre_entregas (cnpj, dt_refer, dt_receb);
CREATE INDEX idx_fre_linhas_conta ON fre_linhas (cnpj, codigo_conta);

CREATE TRIGGER fre_entregas_sem_update BEFORE UPDATE ON fre_entregas
BEGIN SELECT RAISE(ABORT, 'fre_entregas é só de inserção'); END;
CREATE TRIGGER fre_entregas_sem_delete BEFORE DELETE ON fre_entregas
BEGIN SELECT RAISE(ABORT, 'fre_entregas é só de inserção'); END;
CREATE TRIGGER fre_entregas_sem_sobrescrita BEFORE INSERT ON fre_entregas
WHEN EXISTS (
    SELECT 1 FROM fre_entregas WHERE cnpj = NEW.cnpj AND dt_refer = NEW.dt_refer
    AND versao = NEW.versao
)
BEGIN SELECT RAISE(ABORT, 'fre_entregas é só de inserção'); END;

CREATE TRIGGER fre_linhas_sem_update BEFORE UPDATE ON fre_linhas
BEGIN SELECT RAISE(ABORT, 'fre_linhas é só de inserção'); END;
CREATE TRIGGER fre_linhas_sem_delete BEFORE DELETE ON fre_linhas
BEGIN SELECT RAISE(ABORT, 'fre_linhas é só de inserção'); END;
CREATE TRIGGER fre_linhas_sem_sobrescrita BEFORE INSERT ON fre_linhas
WHEN EXISTS (
    SELECT 1 FROM fre_linhas WHERE cnpj = NEW.cnpj AND dt_refer = NEW.dt_refer
    AND versao = NEW.versao AND linha_sha256 = NEW.linha_sha256
)
BEGIN SELECT RAISE(ABORT, 'fre_linhas é só de inserção'); END;
