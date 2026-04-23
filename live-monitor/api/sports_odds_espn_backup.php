<?php
/**
 * ESPN Scoreboard odds backup ingestor.
 *
 * When The Odds API quota is exhausted, rate-limited, or simply returns zero
 * events for a given sport (as happened on 2026-04-23 when NHL/NBA picks went
 * dark despite 3+ games on the schedule), this endpoint fetches scoreboard
 * odds from ESPN's public v2 API and inserts them into lm_sports_odds using
 * synthetic bookmaker keys (espn_<provider>) so the same downstream pipeline
 * (value_bets -> daily_picks -> sports-betting.html) keeps working.
 *
 * ESPN returns 1-3 providers per game (DraftKings, ESPN BET, Caesars, etc.)
 * with spread, overUnder, and home/away moneyLine, which is enough for the
 * value analyzer once the 3-quote minimum is relaxed (see
 * sports_value_analyze_lib.php).
 *
 * PHP 5.2 compatible (no array short syntax, no arrow functions).
 */
require_once dirname(__FILE__) . '/sports_db.php';

$action = isset($_GET['action']) ? $_GET['action'] : 'fetch';

function espn_backup_key_ok($k) {
    return ($k === 'livetrader2026');
}

/**
 * ESPN scoreboard URLs keyed by The-Odds-API sport slug so the backup can be
 * invoked per-sport from sports_odds.php failover logic.
 */
$ESPN_SCOREBOARD_MAP = array(
    'basketball_nba'      => array(
        'url'   => 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard',
        'short' => 'NBA',
    ),
    'icehockey_nhl'       => array(
        'url'   => 'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard',
        'short' => 'NHL',
    ),
    'americanfootball_nfl'=> array(
        'url'   => 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard',
        'short' => 'NFL',
    ),
    'baseball_mlb'        => array(
        'url'   => 'https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard',
        'short' => 'MLB',
    ),
    'basketball_ncaab'    => array(
        'url'   => 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard',
        'short' => 'NCAAB',
    ),
);

/**
 * Convert an American moneyline (e.g. -150, +125) to decimal (1.667, 2.25).
 * Returns 0 when the input is unusable.
 */
function espn_american_to_decimal($ml) {
    if ($ml === null || $ml === '' || !is_numeric($ml)) {
        return 0.0;
    }
    $m = floatval($ml);
    if ($m == 0) {
        return 0.0;
    }
    // Defensive: real moneylines never sit between -100 and +100 exclusive.
    // Reject such values instead of producing absurd decimals (e.g. +5 would
    // otherwise yield 1.05).
    if (abs($m) < 100) {
        return 0.0;
    }
    if ($m > 0) {
        return round(1.0 + ($m / 100.0), 4);
    }
    return round(1.0 + (100.0 / abs($m)), 4);
}

/**
 * Pull one ESPN sport, insert odds rows. Returns summary array.
 */
function espn_backup_fetch_sport($mysqli, $sportKey, $cfg) {
    $out = array(
        'sport'       => $cfg['short'],
        'sport_key'   => $sportKey,
        'events'      => 0,
        'odds_rows'   => 0,
        'skipped'     => 0,
        'providers'   => 0,
        'error'       => '',
    );

    $ctx = stream_context_create(array(
        'http' => array(
            'timeout'    => 15,
            'user_agent' => 'findtorontoevents-backup/1.0',
            'header'     => "Accept: application/json\r\n",
        ),
    ));
    $raw = @file_get_contents($cfg['url'], false, $ctx);
    if ($raw === false) {
        $out['error'] = 'http_fail';
        return $out;
    }
    $data = json_decode($raw, true);
    if (!is_array($data) || !isset($data['events']) || !is_array($data['events'])) {
        $out['error'] = 'json_fail';
        return $out;
    }

    $events = $data['events'];
    $out['events'] = count($events);
    $providersSeen = array();

    for ($ei = 0; $ei < count($events); $ei++) {
        $ev = $events[$ei];
        // Only take scheduled games (not in-progress or finished) for forward-looking picks.
        $statusName = '';
        if (isset($ev['status']['type']['name'])) {
            $statusName = $ev['status']['type']['name'];
        }
        if ($statusName !== 'STATUS_SCHEDULED') {
            $out['skipped']++;
            continue;
        }

        $eid = isset($ev['id']) ? 'espn_' . $ev['id'] : '';
        if ($eid === '') {
            $out['skipped']++;
            continue;
        }

        $comps = isset($ev['competitions']) ? $ev['competitions'] : array();
        if (count($comps) === 0) {
            $out['skipped']++;
            continue;
        }
        $comp = $comps[0];

        // ESPN marks home/away via competitor.homeAway == 'home'|'away'.
        $home = null;
        $away = null;
        $competitors = isset($comp['competitors']) ? $comp['competitors'] : array();
        for ($ci = 0; $ci < count($competitors); $ci++) {
            $c = $competitors[$ci];
            $ha = isset($c['homeAway']) ? $c['homeAway'] : '';
            if ($ha === 'home') {
                $home = $c;
            } else if ($ha === 'away') {
                $away = $c;
            }
        }
        if ($home === null || $away === null) {
            $out['skipped']++;
            continue;
        }

        $homeTeam = isset($home['team']['displayName']) ? $home['team']['displayName'] : '';
        $awayTeam = isset($away['team']['displayName']) ? $away['team']['displayName'] : '';

        $ct = isset($ev['date']) ? $ev['date'] : (isset($comp['date']) ? $comp['date'] : '');
        // ESPN returns ISO8601 like "2026-04-23T23:00Z"; convert to MySQL datetime in UTC.
        $ctSql = '';
        if ($ct !== '') {
            $ts = strtotime($ct);
            if ($ts !== false) {
                $ctSql = gmdate('Y-m-d H:i:s', $ts);
            }
        }
        if ($ctSql === '') {
            $out['skipped']++;
            continue;
        }

        $oddsList = isset($comp['odds']) ? $comp['odds'] : array();
        if (!is_array($oddsList) || count($oddsList) === 0) {
            $out['skipped']++;
            continue;
        }

        // Before inserting, wipe prior ESPN-backup rows for this event so
        // re-runs don't stack duplicate quotes in lm_sports_odds.
        $eidEsc = $mysqli->real_escape_string($eid);
        $mysqli->query(
            "DELETE FROM lm_sports_odds WHERE event_id = '" . $eidEsc . "' "
            . "AND bookmaker_key LIKE 'espn\\_%'"
        );

        for ($oi = 0; $oi < count($oddsList); $oi++) {
            $o = $oddsList[$oi];
            $providerName = isset($o['provider']['name']) ? $o['provider']['name'] : 'ESPN';
            $providerKey = 'espn_' . strtolower(preg_replace('/[^A-Za-z0-9]+/', '_', $providerName));
            $providerKey = trim($providerKey, '_');
            if ($providerKey === 'espn' || $providerKey === 'espn_') {
                $providerKey = 'espn_book';
            }
            $providersSeen[$providerKey] = 1;

            // We only consume H2H moneyline from ESPN (see note below on why
            // spreads/totals are skipped); pull it directly without needing to
            // parse the free-form details string.
            $homeML = null;
            $awayML = null;
            if (isset($o['homeTeamOdds']['moneyLine'])) {
                $homeML = $o['homeTeamOdds']['moneyLine'];
            }
            if (isset($o['awayTeamOdds']['moneyLine'])) {
                $awayML = $o['awayTeamOdds']['moneyLine'];
            }

            // === H2H (moneyline) ===
            if ($homeML !== null && $awayML !== null) {
                $hDec = espn_american_to_decimal($homeML);
                $aDec = espn_american_to_decimal($awayML);
                if ($hDec >= 1.02 && $hDec <= 80.0 && $aDec >= 1.02 && $aDec <= 80.0) {
                    $rows = array(
                        array($homeTeam, $hDec, null),
                        array($awayTeam, $aDec, null),
                    );
                    for ($ri = 0; $ri < count($rows); $ri++) {
                        $out['odds_rows'] += espn_backup_insert_row(
                            $mysqli, $sportKey, $eid, $homeTeam, $awayTeam, $ctSql,
                            $providerName, $providerKey, 'h2h',
                            $rows[$ri][0], $rows[$ri][1], $rows[$ri][2]
                        );
                    }
                }
            }

            // NOTE: ESPN does not publish per-side prices for spreads/totals.
            // We deliberately skip those markets — inserting placeholder -110
            // on both sides just produces devigged truep=0.5 and EV≈-4.5%,
            // which the value analyzer filters out anyway. Storing them would
            // just churn INSERT/DELETE traffic with zero pick-generation
            // benefit. H2H (moneyline) is the ESPN-backed market we rely on.
        }
    }

    $out['providers'] = count($providersSeen);
    return $out;
}

/**
 * Insert a single row into lm_sports_odds. Returns 1 on success, 0 on failure.
 */
function espn_backup_insert_row($mysqli, $sportKey, $eid, $home, $away, $ctSql, $bookName, $bookKey, $market, $outcomeName, $price, $point) {
    $ins = "INSERT INTO lm_sports_odds "
        . "(sport, event_id, home_team, away_team, commence_time, bookmaker, bookmaker_key, market, outcome_name, outcome_price, outcome_point, last_updated) VALUES ('"
        . $mysqli->real_escape_string($sportKey) . "','"
        . $mysqli->real_escape_string($eid) . "','"
        . $mysqli->real_escape_string($home) . "','"
        . $mysqli->real_escape_string($away) . "','"
        . $mysqli->real_escape_string($ctSql) . "','"
        . $mysqli->real_escape_string($bookName) . "','"
        . $mysqli->real_escape_string($bookKey) . "','"
        . $mysqli->real_escape_string($market) . "','"
        . $mysqli->real_escape_string($outcomeName) . "',"
        . floatval($price) . ",";
    if ($point === null) {
        $ins .= "NULL,NOW())";
    } else {
        $ins .= floatval($point) . ",NOW())";
    }
    if ($mysqli->query($ins)) {
        return 1;
    }
    return 0;
}

if ($action === 'fetch') {
    if (!espn_backup_key_ok(isset($_GET['key']) ? $_GET['key'] : '')) {
        echo json_encode(array('ok' => false, 'error' => 'unauthorized'));
        $sports_mysqli->close();
        exit;
    }

    $sportArg = isset($_GET['sport']) ? $_GET['sport'] : 'all';
    $targets = array();
    if ($sportArg === 'all' || $sportArg === '') {
        $targets = array_keys($ESPN_SCOREBOARD_MAP);
    } else {
        // Accept either Odds-API slug or short name (NHL/NBA/NFL/MLB/NCAAB).
        $wanted = strtolower($sportArg);
        foreach ($ESPN_SCOREBOARD_MAP as $k => $cfg) {
            if ($k === $wanted || strtolower($cfg['short']) === $wanted) {
                $targets[] = $k;
                break;
            }
        }
    }

    if (count($targets) === 0) {
        echo json_encode(array('ok' => false, 'error' => 'unknown sport', 'sport_arg' => $sportArg));
        $sports_mysqli->close();
        exit;
    }

    $details = array();
    $totalEvents = 0;
    $totalRows = 0;
    for ($ti = 0; $ti < count($targets); $ti++) {
        $sk = $targets[$ti];
        $cfg = $ESPN_SCOREBOARD_MAP[$sk];
        $r = espn_backup_fetch_sport($sports_mysqli, $sk, $cfg);
        $details[] = $r;
        $totalEvents += $r['events'];
        $totalRows += $r['odds_rows'];
    }

    echo json_encode(array(
        'ok'             => true,
        'source'         => 'espn_scoreboard',
        'sports_queried' => count($targets),
        'events_seen'    => $totalEvents,
        'odds_rows_inserted' => $totalRows,
        'sport_details'  => $details,
        'generated_at'   => date('c'),
    ));
    $sports_mysqli->close();
    exit;
}

if ($action === 'status') {
    // Cheap health probe: how many ESPN-backed rows are currently in the DB
    // for upcoming games, per sport.
    $rows = array();
    $r = $sports_mysqli->query(
        "SELECT sport, COUNT(DISTINCT event_id) AS events, COUNT(*) AS rows_ct, MAX(last_updated) AS last "
        . "FROM lm_sports_odds WHERE bookmaker_key LIKE 'espn\\_%' AND commence_time >= NOW() "
        . "GROUP BY sport"
    );
    if ($r) {
        while ($row = $r->fetch_assoc()) {
            $rows[] = array(
                'sport'       => $row['sport'],
                'events'      => intval($row['events']),
                'odds_rows'   => intval($row['rows_ct']),
                'last_updated'=> $row['last'],
            );
        }
    }
    echo json_encode(array('ok' => true, 'backup_rows' => $rows, 'generated_at' => date('c')));
    $sports_mysqli->close();
    exit;
}

echo json_encode(array('ok' => false, 'error' => 'unknown action'));
$sports_mysqli->close();
