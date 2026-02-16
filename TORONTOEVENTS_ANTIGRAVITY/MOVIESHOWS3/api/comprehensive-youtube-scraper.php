<?php
/**
 * Comprehensive YouTube Video Page Scraper
 * Fetches YouTube video pages directly to extract provider info from titles/descriptions
 */
set_time_limit(600);
header('Content-Type: text/plain; charset=utf-8');

require_once 'db-config.php';

$limit = isset($_GET['limit']) ? (int)$_GET['limit'] : 50;
$offset = isset($_GET['offset']) ? (int)$_GET['offset'] : 0;

echo "=== Comprehensive YouTube Video Scraper ===\n\n";

$pdo = getDbConnection();

// Get movies with YouTube trailer IDs
$stmt = $pdo->prepare("
    SELECT m.id, m.title, t.youtube_id
    FROM movies m
    INNER JOIN trailers t ON m.id = t.movie_id
    WHERE t.youtube_id IS NOT NULL AND t.youtube_id != ''
    ORDER BY m.created_at DESC
    LIMIT :limit OFFSET :offset
");

$stmt->bindValue(':limit', $limit, PDO::PARAM_INT);
$stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
$stmt->execute();
$movies = $stmt->fetchAll(PDO::FETCH_ASSOC);

echo "Processing " . count($movies) . " movies (offset $offset)...\n\n";

$processed = 0;
$found = 0;

// Provider patterns
$providers = array(
    'Netflix' => array('id' => '8', 'patterns' => array('netflix', 'only on netflix', 'netflix original'), 'priority' => 1),
    'Prime Video' => array('id' => '9', 'patterns' => array('prime video', 'amazon prime', 'primevideo'), 'priority' => 2),
    'Disney+' => array('id' => '337', 'patterns' => array('disney+', 'disney plus', 'disneyplus'), 'priority' => 3),
    'Apple TV+' => array('id' => '350', 'patterns' => array('apple tv+', 'apple tv plus', 'apple tv'), 'priority' => 4),
    'Max' => array('id' => '1899', 'patterns' => array('max original', 'hbo max', 'streaming on max'), 'priority' => 5),
    'Paramount+' => array('id' => '531', 'patterns' => array('paramount+', 'paramount plus'), 'priority' => 6),
    'Hulu' => array('id' => '15', 'patterns' => array('hulu original', 'streaming on hulu'), 'priority' => 7),
    'Crave' => array('id' => '230', 'patterns' => array('crave original', 'streaming on crave'), 'priority' => 8)
);

foreach ($movies as $movie) {
    echo "[{$movie['id']}] {$movie['title']}\n";
    echo "  YouTube: {$movie['youtube_id']}\n";

    // Fetch YouTube page HTML
    $url = "https://www.youtube.com/watch?v={$movie['youtube_id']}";

    $ch = curl_init($url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, 15);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    curl_setopt($ch, CURLOPT_USERAGENT, 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36');
    $html = curl_exec($ch);
    curl_close($ch);

    if (!$html) {
        echo "  ⚠️  Failed to fetch video page\n\n";
        $processed++;
        usleep(1000000);
        continue;
    }

    // Extract title from meta tags
    preg_match('/<meta property="og:title" content="([^"]+)"/', $html, $title_matches);
    $title = isset($title_matches[1]) ? $title_matches[1] : '';

    // Extract description from meta tags
    preg_match('/<meta property="og:description" content="([^"]+)"/', $html, $desc_matches);
    $description = isset($desc_matches[1]) ? $desc_matches[1] : '';

    // Extract channel name
    preg_match('/<link itemprop="name" content="([^"]+)"/', $html, $channel_matches);
    $channel = isset($channel_matches[1]) ? $channel_matches[1] : '';

    // Combine all text
    $combined = strtolower($title . ' ' . $description . ' ' . $channel);

    // Detect providers
    $found_providers = array();
    foreach ($providers as $provider_name => $provider_data) {
        foreach ($provider_data['patterns'] as $pattern) {
            if (strpos($combined, $pattern) !== false) {
                $found_providers[] = array(
                    'name' => $provider_name,
                    'id' => $provider_data['id'],
                    'priority' => $provider_data['priority']
                );
                break;
            }
        }
    }

    if (!empty($found_providers)) {
        $names = array();
        foreach ($found_providers as $p) {
            $names[] = $p['name'];
        }
        echo "  ✅ Found: " . implode(', ', $names) . "\n";

        // Insert into database
        foreach ($found_providers as $provider) {
            $logo = getProviderLogo($provider['id']);

            $stmt = $pdo->prepare("
                INSERT INTO streaming_providers
                    (movie_id, provider_id, provider_name, provider_logo, display_priority, is_active)
                VALUES
                    (?, ?, ?, ?, ?, 1)
                ON DUPLICATE KEY UPDATE
                    is_active = 1,
                    last_checked = NOW()
            ");
            $stmt->execute(array(
                $movie['id'],
                $provider['id'],
                $provider['name'],
                $logo,
                $provider['priority']
            ));
        }

        $found++;
    } else {
        echo "  ℹ️  No providers detected\n";
    }

    echo "\n";
    $processed++;

    // Rate limiting
    usleep(2000000); // 2 seconds
}

function getProviderLogo($provider_id) {
    $logos = array(
        '8' => 'https://image.tmdb.org/t/p/original/pbpMk2JmcoNnQwx5JGpXngfoWtp.jpg',
        '119' => 'https://image.tmdb.org/t/p/original/emthp39XA2YScoYL1p0sdbAH2WA.jpg',
        '337' => 'https://image.tmdb.org/t/p/original/7rwgEs15tFwyR9NPQ5vpzxTj19Q.jpg',
        '15' => 'https://image.tmdb.org/t/p/original/zxrVdFjIjLqkfnwyghnfywTn3Lh.jpg',
        '350' => 'https://image.tmdb.org/t/p/original/2E03IAZsX4ZaUqM7tXlctEPMGWS.jpg',
        '1899' => 'https://image.tmdb.org/t/p/original/Ajqyt5aNxNGjmF9uOfxArGrdf3X.jpg',
        '531' => 'https://image.tmdb.org/t/p/original/xbhHHa1YgtpwhC8lb1NQ3ACVcLd.jpg',
        '230' => 'https://image.tmdb.org/t/p/original/pGhEL21HqPycD4gWV8DQ1fKD9HG.jpg'
    );
    return isset($logos[$provider_id]) ? $logos[$provider_id] : '';
}

echo "====================================\n";
echo "SUMMARY: $found movies tagged (out of $processed processed)\n";
echo "Next batch: ?limit=$limit&offset=" . ($offset + $limit) . "\n";
?>
