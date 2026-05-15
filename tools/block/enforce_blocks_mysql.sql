-- Symbol blocking trigger — final safety net for at_raw_picks (MySQL)
-- Paired with Python gate: tools/block/symbol_blocker.py
-- Injected into the main database via tools/admin/deploy_mysql_trigger.py
--
-- BLOCKLIST REVISION 2026-05-14 (swarm 2nd-opinion):
--   Removed CT=F (PF 10.94 winner), AUDJPY=X / NZDJPY=X / CADJPY=X / GBPJPY=X (net positive PF),
--   and 10 EQUITY symbols with n=0 evidence in recent_closed.
--   See reports/portfolio_review_2026-05-14/swarm_pr1024_opinion.md for full rationale.
--   KEEP IN SYNC with symbol_blocker.py.

DROP TRIGGER IF EXISTS block_at_raw_picks_insert;

DELIMITER $$

CREATE TRIGGER block_at_raw_picks_insert
BEFORE INSERT ON at_raw_picks
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);
    IF NEW.symbol IN (
        -- CRYPTO (unverified at recent_closed — keep pending second-surface check)
        'TRXUSDT',
        'MATICUSDT',
        -- FOREX (PF < 1 in recent_closed)
        'EURJPY=X','USDJPY=X',
        -- ETF (PF < 1 in recent_closed)
        'IWM','GLD'
    ) THEN
        SET msg = CONCAT('Blocked symbol insert: ', NEW.symbol);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END$$

DELIMITER ;
-- End trigger
