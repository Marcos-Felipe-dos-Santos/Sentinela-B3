-- D5 (17/12/2026): a última resposta da B3 que a guarda recusou em definitivo, com o motivo e a
-- data. Timeout, erro de rede e erro HTTP não entram aqui.
ALTER TABLE proventos_fila ADD COLUMN rejeicao TEXT;
ALTER TABLE proventos_fila ADD COLUMN rejeitado_em TEXT
    CHECK ((rejeicao IS NULL) = (rejeitado_em IS NULL));
