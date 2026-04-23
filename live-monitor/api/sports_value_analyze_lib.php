<?php
/**
 * Build lm_sports_value_bets from lm_sports_odds (consensus devig + per-book +EV).
 * PHP 5.2 compatible.
 */

function sports_value_line_key($market, $outcome_point) {
    $m = strtolower($market);
    if ($m === 'h2h') {
        return '';
    }
    $p = 0.0;
    if ($outcome_point !== null && $outcome_point !== '') {
        $p = abs(floatval($outcome_point));
    }
    return (string) $p;
}

function sports_value_fmt_point($pt) {
    if ($pt === null || $pt === '') {
        return '';
    }
    $x = floatval($pt);
    if (abs($x - round($x)) < 0.001) {
        return sprintf('%d.00', intval(round($x)));
    }
    return sprintf('%.2f', $x);
}

function sports_value_bet_type_label($market, $outcome_name, $pointRaw) {
    $m = strtolower($market);
    if ($m === 'h2h') {
        return $outcome_name . ' ML';
    }
    if ($m === 'totals') {
        return $outcome_name . ' ' . sports_value_fmt_point($pointRaw);
    }
    $x = floatval($pointRaw);
    $fp = sports_value_fmt_point($pointRaw);
    if ($x > 0) {
        return $outcome_name . ' +' . $fp;
    }
    return $outcome_name . ' ' . $fp;
}

function sports_value_book_is_canadian($bookKey) {
    $k = strtolower($bookKey);
    $ca = array('fanduel', 'draftkings', 'betmgm', 'betrivers', 'espnbet', 'pinnacle', 'coolbet', 'ballybet', 'hardrockbet');
    for ($i = 0; $i < count($ca); $i++) {
        if (strpos($k, $ca[$i]) !== false) {
            return true;
        }
    }
    return false;
}

function sports_value_all_odds_json($quotes) {
    $items = array();
    for ($a = 0; $a < count($quotes); $a++) {
        $items[] = array(
            'book_key' => $quotes[$a]['bookmaker_key'],
            'book_name' => $quotes[$a]['bookmaker'],
            'price' => $quotes[$a]['price'],
            'is_canadian' => sports_value_book_is_canadian($quotes[$a]['bookmaker_key']) ? 1 : 0,
        );
    }
    return json_encode($items);
}

function sports_value_sort_quotes_desc($qa, $qb) {
    if ($qa['price'] == $qb['price']) {
        return 0;
    }
    return ($qa['price'] > $qb['price']) ? -1 : 1;
}

/**
 * Skip exchange/outlier lines that break devig (e.g. Betfair decimal noise, bogus 300.0).
 */
function sports_value_quote_usable($bookKey, $price) {
    if ($price < 1.02 || $price > 80.0) {
        return false;
    }
    $k = strtolower($bookKey);
    if (strpos($k, 'betfair') !== false) {
        return false;
    }
    return true;
}

/**
 * @param resource $mysqli
 * @return array
 */
function sports_value_analyze_run($mysqli, $bankroll, $min_ev_pct) {
    $result = array(
        'inserted' => 0,
        'buckets' => 0,
        'expired' => 0,
        'active_count' => 0,
        'top' => array(),
    );
    if ($bankroll < 1.0) {
        $bankroll = 1000.0;
    }
    if ($min_ev_pct < 0.1) {
        $min_ev_pct = 1.5;
    }

    // Expire stale active rows whose game already started (past commence_time),
    // AND wipe current future-game active rows so fresh insert can repopulate.
    // Without the past-check, rows from prior refreshes stay "active" forever
    // once commence_time passes, polluting value_bets_found and top_bets.
    $mysqli->query("UPDATE lm_sports_value_bets SET status='expired' WHERE status='active' AND commence_time < NOW()");
    $result['expired'] = $mysqli->affected_rows;
    $mysqli->query("UPDATE lm_sports_value_bets SET status='expired' WHERE status='active' AND commence_time >= NOW()");
    $result['expired'] += $mysqli->affected_rows;

    $q = $mysqli->query(
        "SELECT id, sport, event_id, home_team, away_team, commence_time, bookmaker, bookmaker_key, market, outcome_name, outcome_price, outcome_point "
        . "FROM lm_sports_odds WHERE commence_time >= NOW() AND commence_time < DATE_ADD(NOW(), INTERVAL 14 DAY) ORDER BY id DESC"
    );
    $dedupe = array();
    if ($q) {
        while ($r = $q->fetch_assoc()) {
            $ptKey = '';
            if (isset($r['outcome_point']) && $r['outcome_point'] !== null && $r['outcome_point'] !== '') {
                $ptKey = (string) $r['outcome_point'];
            }
            $k2 = $r['event_id'] . "\x1f" . $r['market'] . "\x1f" . $r['outcome_name'] . "\x1f" . $ptKey . "\x1f" . $r['bookmaker_key'];
            if (isset($dedupe[$k2])) {
                continue;
            }
            $dedupe[$k2] = $r;
        }
    }
    $rows = array_values($dedupe);

    $buckets = array();
    for ($ri = 0; $ri < count($rows); $ri++) {
        $r = $rows[$ri];
        $eid = $r['event_id'];
        $market = $r['market'];
        $lk = sports_value_line_key($market, isset($r['outcome_point']) ? $r['outcome_point'] : null);
        $bk = $eid . "\x1f" . $market . "\x1f" . $lk;
        if (!isset($buckets[$bk])) {
            $buckets[$bk] = array(
                'event_id' => $eid,
                'sport' => $r['sport'],
                'home_team' => $r['home_team'],
                'away_team' => $r['away_team'],
                'commence_time' => $r['commence_time'],
                'market' => $market,
                'outcomes' => array(),
            );
        }
        $ptStr = '';
        if (isset($r['outcome_point']) && $r['outcome_point'] !== null && $r['outcome_point'] !== '') {
            $ptStr = (string) $r['outcome_point'];
        }
        $ok = $r['outcome_name'] . "\x1f" . $ptStr;
        if (!isset($buckets[$bk]['outcomes'][$ok])) {
            $buckets[$bk]['outcomes'][$ok] = array(
                'outcome_name' => $r['outcome_name'],
                'point' => $ptStr,
                'quotes' => array(),
            );
        }
        $price = floatval($r['outcome_price']);
        $bkr = isset($r['bookmaker_key']) ? $r['bookmaker_key'] : '';
        if (!sports_value_quote_usable($bkr, $price)) {
            continue;
        }
        $buckets[$bk]['outcomes'][$ok]['quotes'][] = array(
            'bookmaker' => $r['bookmaker'],
            'bookmaker_key' => $bkr,
            'price' => $price,
        );
    }

    $bucketKeys = array_keys($buckets);
    $detected = date('Y-m-d H:i:s');
    for ($bi = 0; $bi < count($bucketKeys); $bi++) {
        $bkey = $bucketKeys[$bi];
        $bucket = $buckets[$bkey];
        $outcomes = $bucket['outcomes'];
        $outList = array_values($outcomes);
        if (count($outList) < 2) {
            continue;
        }
        $result['buckets']++;

        $nOut = count($outList);
        $means = array();
        $inv = array();
        $sumInv = 0.0;
        for ($oi = 0; $oi < $nOut; $oi++) {
            $qs = $outList[$oi]['quotes'];
            if (count($qs) < 1) {
                $means[$oi] = 0.0;
                $inv[$oi] = 0.0;
                continue;
            }
            $s = 0.0;
            for ($qj = 0; $qj < count($qs); $qj++) {
                $s += $qs[$qj]['price'];
            }
            $means[$oi] = $s / count($qs);
            if ($means[$oi] <= 1.01) {
                $inv[$oi] = 0.0;
            } else {
                $inv[$oi] = 1.0 / $means[$oi];
            }
            $sumInv += $inv[$oi];
        }
        if ($sumInv <= 0.00001) {
            continue;
        }

        $truep = array();
        $consImp = array();
        for ($oi = 0; $oi < $nOut; $oi++) {
            $truep[$oi] = $inv[$oi] / $sumInv;
            $qs = $outList[$oi]['quotes'];
            if (count($qs) < 1) {
                $consImp[$oi] = 0.0;
            } else {
                $sx = 0.0;
                for ($qj = 0; $qj < count($qs); $qj++) {
                    $sx += 1.0 / $qs[$qj]['price'];
                }
                $consImp[$oi] = $sx / count($qs);
            }
        }

        for ($oi = 0; $oi < $nOut; $oi++) {
            $qs = $outList[$oi]['quotes'];
            // Minimum-quote guardrail. Normally we require 3+ books so the
            // consensus devig is meaningful. When the ESPN backup source is
            // providing the only quotes (bookmaker_key prefixed with 'espn_')
            // we relax to 1 so NHL/NBA/NFL/MLB picks don't disappear when The
            // Odds API is empty. ESPN's lines already come from major US books
            // (DraftKings/Caesars/ESPN BET) so a single-book quote is still a
            // defensible signal for the paper-trading pipeline.
            $minQuotes = 3;
            $allEspn = true;
            for ($qz = 0; $qz < count($qs); $qz++) {
                $bkz = isset($qs[$qz]['bookmaker_key']) ? $qs[$qz]['bookmaker_key'] : '';
                if (strpos($bkz, 'espn_') !== 0) {
                    $allEspn = false;
                    break;
                }
            }
            if ($allEspn && count($qs) >= 1) {
                $minQuotes = 1;
            }
            if (count($qs) < $minQuotes) {
                continue;
            }
            $p = $truep[$oi];
            $cq = $consImp[$oi];
            $quotesSorted = $qs;
            usort($quotesSorted, 'sports_value_sort_quotes_desc');
            $allJson = sports_value_all_odds_json($quotesSorted);

            for ($qj = 0; $qj < count($qs); $qj++) {
                $quote = $qs[$qj];
                $price = $quote['price'];
                if (!sports_value_quote_usable($quote['bookmaker_key'], $price)) {
                    continue;
                }
                $ev = ($p * $price - 1.0) * 100.0;
                if ($ev < $min_ev_pct) {
                    continue;
                }
                $edge = $ev;
                $denom = $price - 1.0;
                $kfull = 0.0;
                if ($denom > 0.00001) {
                    $kfull = ($p * $price - 1.0) / $denom;
                }
                if ($kfull < 0.0) {
                    $kfull = 0.0;
                }
                $kfrac = $kfull * 0.25;
                $kbet = round($kfrac * $bankroll, 2);
                if ($kbet > 50.0) {
                    $kbet = 50.0;
                }

                $ptRaw = $outList[$oi]['point'];
                $ptUse = ($ptRaw !== '') ? $ptRaw : null;
                $betType = sports_value_bet_type_label($bucket['market'], $outList[$oi]['outcome_name'], $ptUse);
                if (strlen($betType) > 50) {
                    $mshort = strtolower($bucket['market']);
                    if ($mshort === 'h2h') {
                        $on = $outList[$oi]['outcome_name'];
                        $suffix = ' ML';
                        $maxO = 50 - strlen($suffix);
                        if ($maxO < 10) {
                            $maxO = 10;
                        }
                        $betType = substr($on, 0, $maxO) . $suffix;
                    } else {
                        $betType = substr($betType, 0, 50);
                    }
                }

                $eidEsc = $mysqli->real_escape_string($bucket['event_id']);
                $ins = "INSERT INTO lm_sports_value_bets (event_id, sport, home_team, away_team, commence_time, market, bet_type, outcome_name, best_book, best_book_key, best_odds, consensus_implied_prob, true_prob, edge_pct, ev_pct, kelly_fraction, kelly_bet, all_odds, detected_at, status) VALUES ('"
                    . $eidEsc . "','"
                    . $mysqli->real_escape_string($bucket['sport']) . "','"
                    . $mysqli->real_escape_string($bucket['home_team']) . "','"
                    . $mysqli->real_escape_string($bucket['away_team']) . "','"
                    . $mysqli->real_escape_string($bucket['commence_time']) . "','"
                    . $mysqli->real_escape_string($bucket['market']) . "','"
                    . $mysqli->real_escape_string($betType) . "','"
                    . $mysqli->real_escape_string($outList[$oi]['outcome_name']) . "','"
                    . $mysqli->real_escape_string($quote['bookmaker']) . "','"
                    . $mysqli->real_escape_string($quote['bookmaker_key']) . "',"
                    . round($price, 4) . ","
                    . round($cq, 4) . ","
                    . round($p, 4) . ","
                    . round($edge, 2) . ","
                    . round($ev, 2) . ","
                    . round($kfrac, 4) . ","
                    . round($kbet, 2) . ",'"
                    . $mysqli->real_escape_string($allJson) . "','"
                    . $mysqli->real_escape_string($detected) . "','active')";
                if ($mysqli->query($ins)) {
                    $result['inserted']++;
                }
            }
        }
    }

    $nr = $mysqli->query("SELECT COUNT(*) AS c FROM lm_sports_value_bets WHERE status = 'active'");
    if ($nr && ($row = $nr->fetch_assoc())) {
        $result['active_count'] = intval($row['c']);
    }

    $tr = $mysqli->query("SELECT event_id, sport, bet_type, best_book, best_odds, ev_pct FROM lm_sports_value_bets WHERE status = 'active' ORDER BY ev_pct DESC LIMIT 8");
    if ($tr) {
        while ($trow = $tr->fetch_assoc()) {
            $result['top'][] = array(
                'event_id' => $trow['event_id'],
                'sport' => $trow['sport'],
                'bet_type' => $trow['bet_type'],
                'best_book' => $trow['best_book'],
                'best_odds' => floatval($trow['best_odds']),
                'ev_pct' => floatval($trow['ev_pct']),
            );
        }
    }

    return $result;
}
