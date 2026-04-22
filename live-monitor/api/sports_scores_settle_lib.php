<?php
/**
 * The Odds API /scores response → completed-game map + h2h/spreads/totals grading.
 * Shared by sports_bets.php (settle_by_scores) and sports_picks.php (settle_picks).
 * PHP 5.2 compatible.
 */
require_once dirname(__FILE__) . '/odds_api_fetch.php';

/**
 * @param array $games decoded JSON array from /scores
 * @return array event_id => array('home'=>int,'away'=>int,'home_name'=>,'away_name'=>)
 */
function sports_scores_map_from_games_array($games) {
    $scoreMap = array();
    if (!is_array($games)) {
        return $scoreMap;
    }
    for ($gi = 0; $gi < count($games); $gi++) {
        $g = $games[$gi];
        if (!isset($g['completed']) || $g['completed'] !== true) {
            continue;
        }
        if (!isset($g['scores']) || !is_array($g['scores']) || count($g['scores']) < 2) {
            continue;
        }
        $homeScore = null;
        $awayScore = null;
        $homeName = isset($g['home_team']) ? $g['home_team'] : '';
        $awayName = isset($g['away_team']) ? $g['away_team'] : '';
        for ($si = 0; $si < count($g['scores']); $si++) {
            $nm = isset($g['scores'][$si]['name']) ? $g['scores'][$si]['name'] : '';
            $sc = isset($g['scores'][$si]['score']) ? intval($g['scores'][$si]['score']) : null;
            if ($nm === $homeName) {
                $homeScore = $sc;
            } else if ($nm === $awayName) {
                $awayScore = $sc;
            }
        }
        if ($homeScore === null || $awayScore === null) {
            continue;
        }
        if (!isset($g['id'])) {
            continue;
        }
        $scoreMap[$g['id']] = array(
            'home' => $homeScore,
            'away' => $awayScore,
            'home_name' => $homeName,
            'away_name' => $awayName,
        );
    }
    return $scoreMap;
}

/**
 * @param string $sport Odds API sport key
 * @param string $apiKey
 * @param int $daysFrom 1–3 (Odds API limit)
 * @param int $creditsUsed incremented by 2 on attempt
 * @return array|null scoreMap or null if HTTP/JSON failure
 */
function sports_scores_fetch_score_map($sport, $apiKey, $daysFrom, &$creditsUsed) {
    $creditsUsed += 2;
    $scoresUrl = 'https://api.the-odds-api.com/v4/sports/' . urlencode($sport) . '/scores/?daysFrom=' . intval($daysFrom) . '&apiKey=' . urlencode($apiKey);
    $raw = odds_api_http_get($scoresUrl);
    if ($raw === false) {
        return null;
    }
    $games = json_decode($raw, true);
    if (!is_array($games)) {
        return null;
    }
    return sports_scores_map_from_games_array($games);
}

/**
 * Grade one ticket given final scores map row (decimal odds).
 *
 * @param array $sm one entry from score map
 * @param string $market h2h|spreads|totals
 * @param string $pick team name or Over/Under
 * @param float|null $pickPoint spread/total line
 * @param float $odds decimal odds
 * @param float $stake
 * @return array|null array('result'=>won|lost|push, 'pnl'=>float) or null if ungraded
 */
function sports_scores_grade_ticket($sm, $market, $pick, $pickPoint, $odds, $stake) {
    $hs = $sm['home'];
    $as = $sm['away'];
    $m = strtolower($market);
    $result = null;
    $pt = ($pickPoint === null || $pickPoint === '') ? null : floatval($pickPoint);
    if ($m === 'h2h') {
        if ($pick === $sm['home_name']) {
            $result = ($hs > $as) ? 'won' : (($hs < $as) ? 'lost' : 'push');
        } else if ($pick === $sm['away_name']) {
            $result = ($as > $hs) ? 'won' : (($as < $hs) ? 'lost' : 'push');
        }
    } else if ($m === 'spreads') {
        if ($pt === null) {
            return null;
        }
        if ($pick === $sm['home_name']) {
            $adj = $hs + $pt;
            $result = ($adj > $as) ? 'won' : (($adj < $as) ? 'lost' : 'push');
        } else if ($pick === $sm['away_name']) {
            $adj = $as + $pt;
            $result = ($adj > $hs) ? 'won' : (($adj < $hs) ? 'lost' : 'push');
        }
    } else if ($m === 'totals') {
        if ($pt === null) {
            return null;
        }
        $sum = $hs + $as;
        $pickLower = strtolower($pick);
        if ($pickLower === 'over') {
            $result = ($sum > $pt) ? 'won' : (($sum < $pt) ? 'lost' : 'push');
        } else if ($pickLower === 'under') {
            $result = ($sum < $pt) ? 'won' : (($sum > $pt) ? 'lost' : 'push');
        }
    }
    if ($result === null) {
        return null;
    }
    $pnl = 0.0;
    if ($result === 'won') {
        $pnl = round(($odds - 1.0) * $stake, 2);
    } else if ($result === 'lost') {
        $pnl = -1 * round($stake, 2);
    }
    return array('result' => $result, 'pnl' => $pnl);
}
