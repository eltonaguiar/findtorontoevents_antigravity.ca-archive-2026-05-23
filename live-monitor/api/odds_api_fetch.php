<?php
/**
 * Shared HTTP + provider failover helpers for sports odds ingestion.
 * PHP 5.2 compatible.
 */

/**
 * GET a URL, preferring cURL when available.
 *
 * @param string $url
 * @return string|false
 */
function odds_api_http_get($url) {
    if (function_exists('curl_init')) {
        $ch = curl_init();
        if ($ch) {
            curl_setopt($ch, CURLOPT_URL, $url);
            curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
            curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
            curl_setopt($ch, CURLOPT_TIMEOUT, 25);
            curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
            curl_setopt($ch, CURLOPT_USERAGENT, 'FindTorontoEvents/1.0 (sports monitor)');
            $resp = curl_exec($ch);
            curl_close($ch);
            if ($resp !== false && $resp !== '') {
                return $resp;
            }
        }
    }

    $ctx = stream_context_create(array(
        'http' => array(
            'timeout' => 25,
            'user_agent' => 'FindTorontoEvents/1.0 (sports monitor)',
        ),
    ));
    $resp2 = @file_get_contents($url, false, $ctx);
    if ($resp2 !== false && $resp2 !== '') {
        return $resp2;
    }
    return false;
}

/**
 * Build candidate Odds API URLs with region tapering.
 *
 * @param string $sk
 * @param string $apiKey
 * @return array
 */
function odds_api_v4_get_odds_raw($sk, $apiKey) {
    $out = array(
        'raw' => false,
        'url_used' => '',
        'candidates_tried' => 0,
        'region_profile' => '',
    );
    $apiEsc = urlencode($apiKey);
    $base = 'https://api.the-odds-api.com/v4/sports/' . $sk . '/odds/?regions=';
    $tail = '&markets=h2h,spreads,totals&oddsFormat=decimal&apiKey=' . $apiEsc;
    $profiles = array('us,us2,uk,eu', 'us,us2', 'us');

    for ($i = 0; $i < count($profiles); $i++) {
        $url = $base . $profiles[$i] . $tail;
        $out['url_used'] = $url;
        $out['candidates_tried'] = $i + 1;
        $raw = odds_api_http_get($url);
        if ($raw !== false && $raw !== '') {
            $out['raw'] = $raw;
            $out['region_profile'] = $profiles[$i];
            return $out;
        }
    }

    return $out;
}

function odds_api_espn_sport_path($sk) {
    if ($sk === 'basketball_nba') {
        return 'basketball/nba';
    }
    if ($sk === 'basketball_ncaab') {
        return 'basketball/mens-college-basketball';
    }
    if ($sk === 'icehockey_nhl') {
        return 'hockey/nhl';
    }
    if ($sk === 'americanfootball_nfl') {
        return 'football/nfl';
    }
    if ($sk === 'americanfootball_ncaaf') {
        return 'football/college-football';
    }
    if ($sk === 'baseball_mlb') {
        return 'baseball/mlb';
    }
    if ($sk === 'soccer_usa_mls') {
        return 'soccer/usa.1';
    }
    if ($sk === 'americanfootball_cfl') {
        return 'football/cfl';
    }
    return '';
}

/**
 * Safe nested array getter.
 *
 * @param mixed $arr
 * @param array $path
 * @param mixed $default
 * @return mixed
 */
function odds_api_get_path($arr, $path, $default) {
    $cur = $arr;
    for ($i = 0; $i < count($path); $i++) {
        $k = $path[$i];
        if (!is_array($cur) || !isset($cur[$k])) {
            return $default;
        }
        $cur = $cur[$k];
    }
    return $cur;
}

function odds_api_slug($txt) {
    $s = strtolower(trim($txt));
    $s = preg_replace('/[^a-z0-9]+/', '', $s);
    return $s;
}

function odds_api_american_to_decimal($v) {
    $a = floatval($v);
    if ($a === 0.0) {
        return 0;
    }
    if ($a > 0) {
        return round(1.0 + ($a / 100.0), 4);
    }
    return round(1.0 + (100.0 / abs($a)), 4);
}

function odds_api_parse_line_number($txt) {
    if ($txt === null) {
        return null;
    }
    $s = trim(strval($txt));
    if ($s === '') {
        return null;
    }
    $s = preg_replace('/[^0-9\.\-\+]/', '', $s);
    if ($s === '' || !is_numeric($s)) {
        return null;
    }
    return floatval($s);
}

function odds_api_date_param_utc($dayOffset) {
    return gmdate('Ymd', time() + ($dayOffset * 86400));
}

function odds_api_to_sql_datetime($dt) {
    $txt = trim(strval($dt));
    if ($txt === '') {
        return '';
    }
    $txt = str_replace('T', ' ', $txt);
    $txt = preg_replace('/Z$/', '', $txt);
    if (preg_match('/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/', $txt)) {
        $txt .= ':00';
    }
    if (strlen($txt) > 19) {
        $txt = substr($txt, 0, 19);
    }
    return $txt;
}

function odds_api_espn_bookmaker($odds0) {
    $providerName = odds_api_get_path($odds0, array('provider', 'displayName'), '');
    if ($providerName === '') {
        $providerName = odds_api_get_path($odds0, array('provider', 'name'), 'ESPN');
    }
    $providerKey = odds_api_slug($providerName);
    if ($providerKey === '') {
        $providerKey = 'espnapi';
    }
    return array(
        'key' => 'espn_' . $providerKey,
        'title' => 'ESPN / ' . $providerName,
    );
}

function odds_api_espn_market_h2h($odds0, $homeTeam, $awayTeam) {
    $homeOdds = odds_api_get_path($odds0, array('moneyline', 'home', 'close', 'odds'), '');
    if ($homeOdds === '') {
        $homeOdds = odds_api_get_path($odds0, array('moneyline', 'home', 'open', 'odds'), '');
    }
    $awayOdds = odds_api_get_path($odds0, array('moneyline', 'away', 'close', 'odds'), '');
    if ($awayOdds === '') {
        $awayOdds = odds_api_get_path($odds0, array('moneyline', 'away', 'open', 'odds'), '');
    }
    $homeDec = odds_api_american_to_decimal($homeOdds);
    $awayDec = odds_api_american_to_decimal($awayOdds);
    if ($homeDec <= 0 || $awayDec <= 0) {
        return null;
    }
    return array(
        'key' => 'h2h',
        'outcomes' => array(
            array('name' => $homeTeam, 'price' => $homeDec),
            array('name' => $awayTeam, 'price' => $awayDec),
        ),
    );
}

function odds_api_espn_market_spreads($odds0, $homeTeam, $awayTeam) {
    $homeLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('pointSpread', 'home', 'close', 'line'), ''));
    if ($homeLine === null) {
        $homeLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('pointSpread', 'home', 'open', 'line'), ''));
    }
    $awayLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('pointSpread', 'away', 'close', 'line'), ''));
    if ($awayLine === null) {
        $awayLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('pointSpread', 'away', 'open', 'line'), ''));
    }
    if ($homeLine === null && $awayLine === null) {
        $baseSpread = odds_api_get_path($odds0, array('spread'), null);
        if ($baseSpread !== null && is_numeric($baseSpread)) {
            $homeLine = floatval($baseSpread);
            $awayLine = -1 * floatval($baseSpread);
        }
    }
    if ($homeLine === null || $awayLine === null) {
        return null;
    }

    $homeOdds = odds_api_get_path($odds0, array('pointSpread', 'home', 'close', 'odds'), '');
    if ($homeOdds === '') {
        $homeOdds = odds_api_get_path($odds0, array('pointSpread', 'home', 'open', 'odds'), '-110');
    }
    $awayOdds = odds_api_get_path($odds0, array('pointSpread', 'away', 'close', 'odds'), '');
    if ($awayOdds === '') {
        $awayOdds = odds_api_get_path($odds0, array('pointSpread', 'away', 'open', 'odds'), '-110');
    }
    $homeDec = odds_api_american_to_decimal($homeOdds);
    $awayDec = odds_api_american_to_decimal($awayOdds);
    if ($homeDec <= 0) {
        $homeDec = 1.91;
    }
    if ($awayDec <= 0) {
        $awayDec = 1.91;
    }

    return array(
        'key' => 'spreads',
        'outcomes' => array(
            array('name' => $homeTeam, 'price' => $homeDec, 'point' => $homeLine),
            array('name' => $awayTeam, 'price' => $awayDec, 'point' => $awayLine),
        ),
    );
}

function odds_api_espn_market_totals($odds0) {
    $overLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('total', 'over', 'close', 'line'), ''));
    if ($overLine === null) {
        $overLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('total', 'over', 'open', 'line'), ''));
    }
    $underLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('total', 'under', 'close', 'line'), ''));
    if ($underLine === null) {
        $underLine = odds_api_parse_line_number(odds_api_get_path($odds0, array('total', 'under', 'open', 'line'), ''));
    }
    if ($overLine === null && $underLine === null) {
        $baseOu = odds_api_get_path($odds0, array('overUnder'), null);
        if ($baseOu !== null && is_numeric($baseOu)) {
            $overLine = floatval($baseOu);
            $underLine = floatval($baseOu);
        }
    }
    if ($overLine === null || $underLine === null) {
        return null;
    }

    $overOdds = odds_api_get_path($odds0, array('total', 'over', 'close', 'odds'), '');
    if ($overOdds === '') {
        $overOdds = odds_api_get_path($odds0, array('total', 'over', 'open', 'odds'), '-110');
    }
    $underOdds = odds_api_get_path($odds0, array('total', 'under', 'close', 'odds'), '');
    if ($underOdds === '') {
        $underOdds = odds_api_get_path($odds0, array('total', 'under', 'open', 'odds'), '-110');
    }
    $overDec = odds_api_american_to_decimal($overOdds);
    $underDec = odds_api_american_to_decimal($underOdds);
    if ($overDec <= 0) {
        $overDec = 1.91;
    }
    if ($underDec <= 0) {
        $underDec = 1.91;
    }

    return array(
        'key' => 'totals',
        'outcomes' => array(
            array('name' => 'Over', 'price' => $overDec, 'point' => $overLine),
            array('name' => 'Under', 'price' => $underDec, 'point' => $underLine),
        ),
    );
}

/**
 * ESPN scoreboard fallback for upcoming odds.
 *
 * @param string $sk
 * @param array $urlsUsed
 * @param string $error
 * @return array
 */
function odds_api_events_from_espn($sk, &$urlsUsed, &$error) {
    $urlsUsed = array();
    $error = '';
    $path = odds_api_espn_sport_path($sk);
    if ($path === '') {
        $error = 'espn_unsupported_sport';
        return array();
    }

    $seen = array();
    $events = array();
    for ($dayOffset = 0; $dayOffset <= 2; $dayOffset++) {
        $url = 'https://site.api.espn.com/apis/site/v2/sports/' . $path . '/scoreboard?dates=' . odds_api_date_param_utc($dayOffset);
        $urlsUsed[] = $url;
        $raw = odds_api_http_get($url);
        if ($raw === false || $raw === '') {
            continue;
        }
        $json = json_decode($raw, true);
        if (!is_array($json) || !isset($json['events']) || !is_array($json['events'])) {
            continue;
        }

        for ($i = 0; $i < count($json['events']); $i++) {
            $ev = $json['events'][$i];
            $comp = odds_api_get_path($ev, array('competitions', 0), array());
            $odds0 = array();
            if (isset($comp['odds'][0]) && is_array($comp['odds'][0])) {
                $odds0 = $comp['odds'][0];
            } else if (isset($ev['odds'][0]) && is_array($ev['odds'][0])) {
                $odds0 = $ev['odds'][0];
            }
            if (!is_array($odds0) || count($odds0) < 1) {
                continue;
            }
            $competitors = isset($comp['competitors']) ? $comp['competitors'] : array();
            $homeTeam = '';
            $awayTeam = '';
            for ($ci = 0; $ci < count($competitors); $ci++) {
                $side = isset($competitors[$ci]['homeAway']) ? $competitors[$ci]['homeAway'] : '';
                $teamName = odds_api_get_path($competitors[$ci], array('team', 'displayName'), '');
                if ($side === 'home') {
                    $homeTeam = $teamName;
                } else if ($side === 'away') {
                    $awayTeam = $teamName;
                }
            }
            if ($homeTeam === '' || $awayTeam === '') {
                continue;
            }

            $eventId = isset($ev['id']) ? 'espn_' . $ev['id'] : '';
            if ($eventId === '') {
                continue;
            }
            if (isset($seen[$eventId])) {
                continue;
            }

            $markets = array();
            $h2h = odds_api_espn_market_h2h($odds0, $homeTeam, $awayTeam);
            if ($h2h !== null) {
                $markets[] = $h2h;
            }
            $spreads = odds_api_espn_market_spreads($odds0, $homeTeam, $awayTeam);
            if ($spreads !== null) {
                $markets[] = $spreads;
            }
            $totals = odds_api_espn_market_totals($odds0);
            if ($totals !== null) {
                $markets[] = $totals;
            }
            if (count($markets) < 1) {
                continue;
            }

            $book = odds_api_espn_bookmaker($odds0);
            $events[] = array(
                'id' => $eventId,
                'home_team' => $homeTeam,
                'away_team' => $awayTeam,
                'commence_time' => isset($ev['date']) ? $ev['date'] : gmdate('c'),
                'bookmakers' => array(array(
                    'key' => $book['key'],
                    'title' => $book['title'],
                    'markets' => $markets,
                )),
            );
            $seen[$eventId] = true;
        }
    }

    if (count($events) < 1) {
        $error = 'espn_no_events';
    }

    return $events;
}

/**
 * Unified odds fetch chain:
 * 1) The Odds API (transport + region taper)
 * 2) ESPN scoreboard API (today + next 2 UTC dates)
 *
 * @param string $sk
 * @param string $apiKey
 * @return array
 */
function odds_api_get_events_with_failover($sk, $apiKey) {
    $out = array(
        'events' => array(),
        'source' => 'none',
        'url_used' => '',
        'candidates_tried' => 0,
        'region_profile' => '',
        'credits_used' => 0,
        'errors' => array(),
        'fallback_used' => false,
    );

    if (trim($apiKey) !== '') {
        $rawRes = odds_api_v4_get_odds_raw($sk, $apiKey);
        $out['url_used'] = $rawRes['url_used'];
        $out['candidates_tried'] = intval($rawRes['candidates_tried']);
        $out['region_profile'] = $rawRes['region_profile'];
        if ($rawRes['raw'] !== false && $rawRes['raw'] !== '') {
            $out['credits_used'] = 1;
            $data = json_decode($rawRes['raw'], true);
            if (is_array($data) && count($data) > 0) {
                $out['events'] = $data;
                $out['source'] = 'the_odds_api';
                return $out;
            }
            if (is_array($data)) {
                $out['errors'][] = 'the_odds_no_events';
            } else {
                $out['errors'][] = 'the_odds_json_fail';
            }
        } else {
            $out['errors'][] = 'the_odds_http_fail';
        }
    } else {
        $out['errors'][] = 'the_odds_key_missing';
    }

    $espnUrls = array();
    $espnErr = '';
    $espnEvents = odds_api_events_from_espn($sk, $espnUrls, $espnErr);
    if (count($espnEvents) > 0) {
        $out['events'] = $espnEvents;
        $out['source'] = 'espn_scoreboard_api';
        $out['fallback_used'] = true;
        if (count($espnUrls) > 0) {
            $out['url_used'] = $espnUrls[count($espnUrls) - 1];
        }
        return $out;
    }
    if ($espnErr !== '') {
        $out['errors'][] = $espnErr;
    }

    return $out;
}
