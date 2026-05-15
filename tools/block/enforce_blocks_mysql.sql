-- Symbol blocking trigger — final safety net for at_raw_picks (MySQL)
-- Paired with Python gate: tools/block/symbol_blocker.py
-- Injected into the main database via migration in alpha_engine/mysql_trading_sync.py

-- NOTE: MySQL triggers do not support the SQLite-flavoured `WHEN ... BEGIN ... END`
-- shape. Use `IF ... THEN ... END IF;` inside a `BEGIN ... END` block. The trigger
-- name + statement-delimiter dance is required because the trigger body itself
-- contains semicolons.

DROP TRIGGER IF EXISTS block_at_raw_picks_insert;

DELIMITER $$

CREATE TRIGGER block_at_raw_picks_insert
BEFORE INSERT ON at_raw_picks
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);
    IF NEW.symbol IN (
        -- CRYPTO bleeders
        'TRXUSDT',
        'MATICUSDT',
        -- COMMODITY bleeders
        'CT=F','KC=F','CL=F','SI=F','GC=F',
        -- FOREX JPY-cross bleeders
        'USDJPY=X','EURJPY=X','GBPJPY=X','AUDJPY=X','NZDJPY=X','CADJPY=X',
        -- ETF misalignments
        'IWM','GLD',
        -- EQUITY divergences
        'CENC','GFI','BTU','AGQC','VER','MGM','CHW','OPRA','PLTR','PCRX'
    ) THEN
        SET msg = CONCAT('Blocked symbol insert: ', NEW.symbol);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END$$

DELIMITER ;
-- End trigger
