<?php
/**
 * Odds API proxy + lm_sports_odds read/write.
 * PHP 5.2 compatible.
 */
require_once dirname(__FILE__) . '/sports_db.php';

$action = isset($_GET['action']) ? $_GET['action'] : 'get';

function sports_odds_key_ok($k) {
    return ($k === 'livetrader2026');
}

$SPORT_TARGETS = array(
    array('key' => 'basketball_nba', 'short' => 'NBA', 'title' => 'NBA'),
    array('key' => 'basketball_ncaab', 'short' => 'NCAAB', 'title' => 'NCAAB'),
    array('key' => 'icehockey_nhl', 'short' => 'NHL', 'title' => 'NHL'),
    array('key' => 'americanfootball_nfl', 'short' => 'NFL', 'title' => 'NFL'),
    array('key' => 'baseball_mlb', 'short' => 'MLB', 'title' => 'MLB'),
    array('key' => 'soccer_usa_mls', 'short' => 'MLS', 'title' => 'MLS'),
);

function sports_odds_ca_flag($bookKey) {
    $k = strtolower($bookKey);
    $ca = array('fanduel', 'draftkings', 'betmgm', 'betrivers', 'espnbet', 'pinnacle', 'coolbet');
    for ($i = 0; $i < count($ca); $i++) {
        if (strpos($k, $ca[$i]) !== false) {
            return true;
        }
    }
    return false;
}

if ($action === 'sports') {
    $active = array();
    for ($i = 0; $i < count($SPORT_TARGETS); $i++) {
        $active[] = array('short_name' => $SPORT_TARGETS[$i]['short'], 'title' => $SPORT_TARGETS[$i]['title']);
    }
    echo json_encode(array('ok' => true, 'active_sports' => $active, 'all_target' => count($SPORT_TARGETS)));
    $sports_mysqli->close();
    exit;
}

if ($action === 'credit_usage') {
    $lim = 500;
    $used = 0;
    $r = $sports_mysqli->query("SELECT COALESCE(SUM(credits_used),0) AS u FROM lm_sports_credit_usage WHERE request_time >= DATE_FORMAT(NOW(), '%Y-%m-01 00:00:00')");
    if ($r && ($row = $r->fetch_assoc())) {
        $used = intval($row['u']);
    }
    $rem = $lim - $used;
    if ($rem < 0) {
        $rem = 0;
    }
    $lastRem = null;
    $r2 = $sports_mysqli->query("SELECT credits_remaining FROM lm_sports_credit_usage ORDER BY id DESC LIMIT 1");
    if ($r2 && ($row2 = $r2->fetch_assoc()) && $row2['credits_remaining'] !== null) {
        $lastRem = intval($row2['credits_remaining']);
    }
    echo json_encode(array(
        'ok' => true,
        'monthly_used' => $used,
        'monthly_limit' => $lim,
        'monthly_remaining' => $rem,
        'credits_remaining' => $lastRem,
        'pct_used' => ($lim > 0) ? round(100.0 * $used / $lim, 1) : 0,
    ));
    $sports_mysqli->close();
    exit;
}

if ($action === 'get') {
    $hours = isset($_GET['hours']) ? intval($_GET['hours']) : 48;
    if ($hours < 1) {
        $hours = 48;
    }
    if ($hours > 168) {
        $hours = 168;
    }
    $sportFilter = isset($_GET['sport']) ? $_GET['sport'] : 'all';
    $cut = time() + $hours * 3600;
    $where = "commence_time <= FROM_UNIXTIME(" . intval($cut) . ") AND commence_time >= NOW()";
    if ($sportFilter !== '' && $sportFilter !== 'all') {
        $sp = $sports_mysqli->real_escape_string(strtolower($sportFilter));
        if ($sportFilter === 'NBA') {
            $where .= " AND sport LIKE '%basketball_nba%'";
        } else if ($sportFilter === 'NHL') {
            $where .= " AND sport LIKE '%icehockey_nhl%'";
        } else if ($sportFilter === 'NFL') {
            $where .= " AND sport LIKE '%americanfootball_nfl%'";
        } else if ($sportFilter === 'MLB') {
            $where .= " AND sport LIKE '%baseball_mlb%'";
        } else if ($sportFilter === 'MLS') {
            $where .= " AND sport LIKE '%soccer_usa_mls%'";
        } else if ($sportFilter === 'NCAAB') {
            $where .= " AND sport LIKE '%basketball_ncaab%'";
        } else {
            $where .= " AND sport = '" . $sp . "'";
        }
    }
    $r = $sports_mysqli->query("SELECT * FROM lm_sports_odds WHERE " . $where . " ORDER BY commence_time ASC LIMIT 8000");
    $byEvent = array();
    if ($r) {
        while ($row = $r->fetch_assoc()) {
            $eid = $row['event_id'];
            if (!isset($byEvent[$eid])) {
                $byEvent[$eid] = array(
                    'event_id' => $eid,
                    'sport' => $row['sport'],
                    'sport_short' => '',
                    'home_team' => $row['home_team'],
                    'away_team' => $row['away_team'],
                    'commence_time' => $row['commence_time'],
                    'game_date' => substr($row['commence_time'], 0, 10),
                    'bookmakers' => array(),
                );
            }
            $bk = $row['bookmaker_key'];
            if (!isset($byEvent[$eid]['bookmakers'][$bk])) {
                $byEvent[$eid]['bookmakers'][$bk] = array(
                    'key' => $bk,
                    'name' => $row['bookmaker'],
                    'is_canadian' => sports_odds_ca_flag($bk),
                    'markets' => array(),
                );
            }
            $mkey = $row['market'];
            if (!isset($byEvent[$eid]['bookmakers'][$bk]['markets'][$mkey])) {
                $byEvent[$eid]['bookmakers'][$bk]['markets'][$mkey] = array('key' => $mkey, 'outcomes' => array());
            }
            $byEvent[$eid]['bookmakers'][$bk]['markets'][$mkey]['outcomes'][] = array(
                'name' => $row['outcome_name'],
                'price' => floatval($row['outcome_price']),
                'point' => $row['outcome_point'],
            );
        }
    }
    $events = array();
    foreach ($byEvent as $eid => $ev) {
        $bks = array();
        foreach ($ev['bookmakers'] as $bk => $bm) {
            $mkts = array();
            foreach ($bm['markets'] as $mk => $m) {
                $mkts[] = $m;
            }
            $bm['markets'] = $mkts;
            $bks[] = $bm;
        }
        $ev['bookmakers'] = $bks;
        $events[] = $ev;
    }
    echo json_encode(array('ok' => true, 'events' => $events));
    $sports_mysqli->close();
    exit;
}

if ($action === 'fetch') {
    if (!sports_odds_key_ok(isset($_GET['key']) ? $_GET['key'] : '')) {
        echo json_encode(array('ok' => false, 'error' => 'unauthorized'));
        $sports_mysqli->close();
        exit;
    }
    require_once dirname(__FILE__) . '/db_config.php';
    $apiKey = isset($THE_ODDS_API_KEY) ? $THE_ODDS_API_KEY : '';
    if ($apiKey === '') {
        echo json_encode(array('ok' => false, 'error' => 'missing THE_ODDS_API_KEY'));
        $sports_mysqli->close();
        exit;
    }
    // Hard-stop: if monthly budget is exhausted, skip the fetch entirely.
    // Prevents hammering The Odds API with doomed requests and wasting its
    // 1-per-region-per-market cost once quota is depleted. Reserve buffer=20.
    $preCu = $sports_mysqli->query("SELECT COALESCE(SUM(credits_used),0) AS u FROM lm_sports_credit_usage WHERE request_time >= DATE_FORMAT(NOW(), '%Y-%m-01 00:00:00')");
    $preUsed = 0;
    if ($preCu && ($preRow = $preCu->fetch_assoc())) {
        $preUsed = intval($preRow['u']);
    }
    $preRem = 500 - $preUsed;
    if ($preRem <= 20) {
        echo json_encode(array(
            'ok' => false,
            'error' => 'monthly_budget_exhausted',
            'monthly_used' => $preUsed,
            'monthly_limit' => 500,
            'monthly_remaining' => ($preRem > 0 ? $preRem : 0),
            'hint' => 'Budget buffer (20 credits) reached; fetch skipped. Resets on 1st of month.',
        ));
        $sports_mysqli->close();
        exit;
    }

    $budget = isset($_GET['budget_safe']) ? true : false;
    $indices = array();
    $budgetRotationGroup = null;
    if ($budget) {
        $dayRuns = 0;
        $rSlot = $sports_mysqli->query("SELECT COUNT(*) AS c FROM lm_sports_credit_usage WHERE request_time >= CURDATE()");
        if ($rSlot && ($row = $rSlot->fetch_assoc())) {
            $dayRuns = intval($row['c']);
        }
        $budgetRotationGroup = $dayRuns % 2;
        if ($budgetRotationGroup === 0) {
            $indices = array(0, 1, 2);
        } else {
            $indices = array(3, 4, 5);
        }
    } else {
        for ($ij = 0; $ij < count($SPORT_TARGETS); $ij++) {
            $indices[] = $ij;
        }
    }
    $rowsTotal = 0;
    $eventsCached = 0;
    $details = array();
    $creditsThisRun = 0;
    for ($ii = 0; $ii < count($indices); $ii++) {
        $si = $indices[$ii];
        $sk = $SPORT_TARGETS[$si]['key'];
        $url = 'https://api.the-odds-api.com/v4/sports/' . $sk . '/odds/?regions=us,us2,uk,eu&markets=h2h,spreads,totals&oddsFormat=decimal&apiKey=' . urlencode($apiKey);
        $raw = @file_get_contents($url);
        if ($raw === false) {
            $details[] = array('short_name' => $SPORT_TARGETS[$si]['short'], 'events' => 0, 'odds_rows' => 0, 'error' => 'http_fail');
            continue;
        }
        $data = json_decode($raw, true);
        if (!is_array($data)) {
            $details[] = array('short_name' => $SPORT_TARGETS[$si]['short'], 'events' => 0, 'odds_rows' => 0, 'error' => 'json_fail');
            continue;
        }
        $eventsCached += count($data);
        $rowsSport = 0;
        $creditsThisRun += 1;
        for ($ei = 0; $ei < count($data); $ei++) {
            $ev = $data[$ei];
            $eid = isset($ev['id']) ? $ev['id'] : '';
            $ht = isset($ev['home_team']) ? $ev['home_team'] : '';
            $at = isset($ev['away_team']) ? $ev['away_team'] : '';
            $ct = isset($ev['commence_time']) ? $ev['commence_time'] : '';
            $ctSql = str_replace('T', ' ', substr($ct, 0, 19));
            $bms = isset($ev['bookmakers']) ? $ev['bookmakers'] : array();
            for ($bi = 0; $bi < count($bms); $bi++) {
                $bm = $bms[$bi];
                $bkey = isset($bm['key']) ? $bm['key'] : '';
                $bname = isset($bm['title']) ? $bm['title'] : $bkey;
                $mkts = isset($bm['markets']) ? $bm['markets'] : array();
                for ($mi = 0; $mi < count($mkts); $mi++) {
                    $m = $mkts[$mi];
                    $mkey = isset($m['key']) ? $m['key'] : '';
                    $ocs = isset($m['outcomes']) ? $m['outcomes'] : array();
                    for ($oi = 0; $oi < count($ocs); $oi++) {
                        $oc = $ocs[$oi];
                        $on = isset($oc['name']) ? $oc['name'] : '';
                        $pr = isset($oc['price']) ? floatval($oc['price']) : 0;
                        $pt = null;
                        if (isset($oc['point'])) {
                            $pt = floatval($oc['point']);
                        }
                        $ins = "INSERT INTO lm_sports_odds (sport, event_id, home_team, away_team, commence_time, bookmaker, bookmaker_key, market, outcome_name, outcome_price, outcome_point, last_updated) VALUES ('"
                            . $sports_mysqli->real_escape_string($sk) . "','"
                            . $sports_mysqli->real_escape_string($eid) . "','"
                            . $sports_mysqli->real_escape_string($ht) . "','"
                            . $sports_mysqli->real_escape_string($at) . "','"
                            . $sports_mysqli->real_escape_string($ctSql) . "','"
                            . $sports_mysqli->real_escape_string($bname) . "','"
                            . $sports_mysqli->real_escape_string($bkey) . "','"
                            . $sports_mysqli->real_escape_string($mkey) . "','"
                            . $sports_mysqli->real_escape_string($on) . "',"
                            . $pr . ",";
                        if ($pt === null) {
                            $ins .= "NULL,NOW())";
                        } else {
                            $ins .= $pt . ",NOW())";
                        }
                        if ($sports_mysqli->query($ins)) {
                            $rowsSport++;
                        }
                    }
                }
            }
        }
        $rowsTotal += $rowsSport;
        $cu = $sports_mysqli->query("SELECT COALESCE(SUM(credits_used),0) AS u FROM lm_sports_credit_usage WHERE request_time >= DATE_FORMAT(NOW(), '%Y-%m-01 00:00:00')");
        $monthSoFar = 0;
        if ($cu && ($crow = $cu->fetch_assoc())) {
            $monthSoFar = intval($crow['u']);
        }
        $newMonthTotal = $monthSoFar + 1;
        $remAfter = 500 - $newMonthTotal;
        if ($remAfter < 0) {
            $remAfter = 0;
        }
        $sports_mysqli->query("INSERT INTO lm_sports_credit_usage (request_time, sport, credits_used, credits_remaining) VALUES (NOW(), '" . $sports_mysqli->real_escape_string($sk) . "', 1, " . intval($remAfter) . ")");
        $details[] = array('short_name' => $SPORT_TARGETS[$si]['short'], 'events' => count($data), 'odds_rows' => $rowsSport);
    }
    $cu2 = $sports_mysqli->query("SELECT COALESCE(SUM(credits_used),0) AS u FROM lm_sports_credit_usage WHERE request_time >= DATE_FORMAT(NOW(), '%Y-%m-01 00:00:00')");
    $monthUsed = 0;
    if ($cu2 && ($cr2 = $cu2->fetch_assoc())) {
        $monthUsed = intval($cr2['u']);
    }
    $monthRem = 500 - $monthUsed;
    if ($monthRem < 0) {
        $monthRem = 0;
    }
    $lr = $sports_mysqli->query("SELECT credits_remaining FROM lm_sports_credit_usage ORDER BY id DESC LIMIT 1");
    $creditsRem = $monthRem;
    if ($lr && ($lrow = $lr->fetch_assoc()) && $lrow['credits_remaining'] !== null) {
        $creditsRem = intval($lrow['credits_remaining']);
    }
    $outFetch = array(
        'ok' => true,
        'sports_fetched' => count($indices),
        'events_cached' => $eventsCached,
        'odds_rows' => $rowsTotal,
        'credits_used' => $creditsThisRun,
        'credits_remaining' => $creditsRem,
        'monthly_used' => $monthUsed,
        'monthly_remaining' => $monthRem,
        'sport_details' => $details,
    );
    if ($budgetRotationGroup !== null) {
        $outFetch['budget_rotation_group'] = $budgetRotationGroup;
        $outFetch['budget_indices'] = $indices;
    }
    echo json_encode($outFetch);
    $sports_mysqli->close();
    exit;
}

if ($action === 'fetch_with_backup') {
    // Unified failover entrypoint. Runs The Odds API primary fetch (budget-safe),
    // then for each target sport with zero fresh future rows in lm_sports_odds
    // calls sports_odds_espn_backup.php (?action=fetch&sport=<short>) so we
    // never go dark on NHL/NBA/NFL/MLB picks when the primary API is rate-
    // limited, rotated-out, or returns empty.
    if (!sports_odds_key_ok(isset($_GET['key']) ? $_GET['key'] : '')) {
        echo json_encode(array('ok' => false, 'error' => 'unauthorized'));
        $sports_mysqli->close();
        exit;
    }

    // --- Step 1: run the primary fetch in-process by re-dispatching the 'fetch'
    // action. We do it via an internal cURL hop to the same host so we don't
    // have to refactor the large primary block into a function right now. This
    // is safe because the primary script shares the DB connection pool and
    // enforces its own budget guardrails.
    $scheme = (isset($_SERVER['HTTPS']) && $_SERVER['HTTPS'] === 'on') ? 'https' : 'http';
    $host = isset($_SERVER['HTTP_HOST']) ? $_SERVER['HTTP_HOST'] : 'findtorontoevents.ca';
    $self = $scheme . '://' . $host . '/live-monitor/api/sports_odds.php';

    $primaryUrl = $self . '?action=fetch&budget_safe=1&key=' . urlencode('livetrader2026');
    if (isset($_GET['no_budget_safe'])) {
        $primaryUrl = $self . '?action=fetch&key=' . urlencode('livetrader2026');
    }
    $primaryRaw = @file_get_contents($primaryUrl);
    $primary = array('ok' => false, 'error' => 'primary_unreachable');
    if ($primaryRaw !== false) {
        $tmp = json_decode($primaryRaw, true);
        if (is_array($tmp)) {
            $primary = $tmp;
        }
    }

    // --- Step 2: per-sport audit. For each target sport, count fresh future
    // rows. If zero, invoke the ESPN backup for that sport.
    $backupDetails = array();
    $backupRowsTotal = 0;
    $backupSportsRun = 0;
    $primaryZeroSports = array();

    for ($si = 0; $si < count($SPORT_TARGETS); $si++) {
        $sk = $SPORT_TARGETS[$si]['key'];
        $short = $SPORT_TARGETS[$si]['short'];
        $skEsc = $sports_mysqli->real_escape_string($sk);
        // Require rows that are BOTH upcoming and recently updated (<=24h).
        // Without the freshness clause, a stale row from last week would
        // silently suppress the backup and NHL/NBA would stay dark.
        $cq = $sports_mysqli->query(
            "SELECT COUNT(DISTINCT event_id) AS c FROM lm_sports_odds "
            . "WHERE sport = '" . $skEsc . "' AND commence_time >= NOW() "
            . "AND commence_time < DATE_ADD(NOW(), INTERVAL 2 DAY) "
            . "AND last_updated >= DATE_SUB(NOW(), INTERVAL 24 HOUR)"
        );
        $eventsNow = 0;
        if ($cq && ($crow = $cq->fetch_assoc())) {
            $eventsNow = intval($crow['c']);
        }
        if ($eventsNow > 0) {
            continue;
        }
        $primaryZeroSports[] = $short;

        // Only run ESPN backup for sports we have ESPN coverage for.
        $espnEligible = array('NBA', 'NHL', 'NFL', 'MLB', 'NCAAB');
        if (!in_array($short, $espnEligible)) {
            continue;
        }

        $backupUrl = $scheme . '://' . $host . '/live-monitor/api/sports_odds_espn_backup.php'
            . '?action=fetch&key=' . urlencode('livetrader2026') . '&sport=' . urlencode($sk);
        $backupRaw = @file_get_contents($backupUrl);
        $backupSportsRun++;
        if ($backupRaw === false) {
            $backupDetails[] = array('sport' => $short, 'ok' => false, 'error' => 'backup_unreachable');
            continue;
        }
        $bj = json_decode($backupRaw, true);
        if (!is_array($bj) || !isset($bj['ok']) || !$bj['ok']) {
            $backupDetails[] = array('sport' => $short, 'ok' => false, 'error' => 'backup_fail', 'raw' => substr($backupRaw, 0, 200));
            continue;
        }
        $rowsIns = intval($bj['odds_rows_inserted']);
        $backupRowsTotal += $rowsIns;
        $backupDetails[] = array(
            'sport'     => $short,
            'ok'        => true,
            'events_seen' => intval($bj['events_seen']),
            'odds_rows' => $rowsIns,
            'details'   => isset($bj['sport_details']) ? $bj['sport_details'] : array(),
        );
    }

    echo json_encode(array(
        'ok'                    => true,
        'primary'               => $primary,
        'primary_zero_sports'   => $primaryZeroSports,
        'backup_sports_run'     => $backupSportsRun,
        'backup_rows_inserted'  => $backupRowsTotal,
        'backup_details'        => $backupDetails,
        'generated_at'          => date('c'),
    ));
    $sports_mysqli->close();
    exit;
}

echo json_encode(array('ok' => false, 'error' => 'unknown action'));
$sports_mysqli->close();
