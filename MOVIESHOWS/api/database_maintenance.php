<?php
/**
 * Database Maintenance API
 * Triggered by GitHub Actions to run maintenance tasks on remote server
 * 
 * Usage:
 *   GET /api/database_maintenance.php?key=SECRET_KEY&action=check
 *   GET /api/database_maintenance.php?key=SECRET_KEY&action=integrity_check
 *   GET /api/database_maintenance.php?key=SECRET_KEY&action=fix_ids&limit=100
 *   GET /api/database_maintenance.php?key=SECRET_KEY&action=sync_metadata&limit=100
 *   GET /api/database_maintenance.php?key=SECRET_KEY&action=update_streaming&region=US&limit=200
 */

header('Content-Type: application/json');
header('Cache-Control: no-cache');

// Configuration - These should be set in environment variables or config file
$DB_HOST = 'mysql.50webs.com';
$DB_USER = 'ejaguiar1_tvmoviestrailers';
$DB_PASS = 'D41$4Jci6T9W2PsJdagLEr*KMo96nrCD';
$DB_NAME = 'ejaguiar1_tvmoviestrailers';

$VALID_KEY = 'ms2_maintenance_2026'; // Change this to a secure key
$TMDB_API_KEY = ''; // Set via environment or config
$OMDB_API_KEY = ''; // Set via environment or config

// Override with environment variables if available
if (getenv('MAINTENANCE_KEY')) $VALID_KEY = getenv('MAINTENANCE_KEY');
if (getenv('TMDB_API_KEY')) $TMDB_API_KEY = getenv('TMDB_API_KEY');
if (getenv('OMDB_API_KEY')) $OMDB_API_KEY = getenv('OMDB_API_KEY');

// Check authentication
$provided_key = $_GET['key'] ?? '';
if ($provided_key !== $VALID_KEY) {
    http_response_code(401);
    echo json_encode(['error' => 'Unauthorized', 'status' => 'failed']);
    exit;
}

// Get action
$action = $_GET['action'] ?? 'check';
$limit = min(intval($_GET['limit'] ?? 100), 500);
$region = $_GET['region'] ?? 'US';

// Database connection
try {
    $pdo = new PDO("mysql:host=$DB_HOST;dbname=$DB_NAME;charset=utf8mb4", $DB_USER, $DB_PASS);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
} catch (PDOException $e) {
    echo json_encode(['error' => 'Database connection failed: ' . $e->getMessage(), 'status' => 'failed']);
    exit;
}

// Response structure
$response = [
    'status' => 'success',
    'action' => $action,
    'timestamp' => date('Y-m-d H:i:s'),
    'results' => []
];

// Execute action
switch ($action) {
    case 'check':
    case 'integrity_check':
        $response['results'] = runIntegrityCheck($pdo);
        break;
        
    case 'fix_ids':
        if (empty($TMDB_API_KEY)) {
            $response['status'] = 'failed';
            $response['error'] = 'TMDB_API_KEY not configured';
        } else {
            $response['results'] = fixMissingIds($pdo, $TMDB_API_KEY, $limit);
        }
        break;
        
    case 'sync_metadata':
        if (empty($TMDB_API_KEY)) {
            $response['status'] = 'failed';
            $response['error'] = 'TMDB_API_KEY not configured';
        } else {
            $response['results'] = syncTMDBMetadata($pdo, $TMDB_API_KEY, $limit);
        }
        break;
        
    case 'fix_ratings':
        if (empty($OMDB_API_KEY)) {
            $response['status'] = 'failed';
            $response['error'] = 'OMDB_API_KEY not configured';
        } else {
            $response['results'] = fixRatings($pdo, $OMDB_API_KEY, $limit);
        }
        break;
        
    case 'update_streaming':
        if (empty($TMDB_API_KEY)) {
            $response['status'] = 'failed';
            $response['error'] = 'TMDB_API_KEY not configured';
        } else {
            $response['results'] = updateStreamingAvailability($pdo, $TMDB_API_KEY, $region, $limit);
        }
        break;
        
    case 'full_report':
        $response['results'] = generateFullReport($pdo);
        break;
        
    default:
        $response['status'] = 'failed';
        $response['error'] = 'Unknown action: ' . $action;
        http_response_code(400);
}

echo json_encode($response, JSON_PRETTY_PRINT);

// ============================================================================
// FUNCTIONS
// ============================================================================

function runIntegrityCheck($pdo) {
    $results = [];
    
    // Basic counts
    $counts = $pdo->query("
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN type = 'movie' THEN 1 ELSE 0 END) as movies,
            SUM(CASE WHEN type = 'tv' OR type = 'tv_series' THEN 1 ELSE 0 END) as tv_series
        FROM movies
    ")->fetch(PDO::FETCH_ASSOC);
    $results['basic_counts'] = $counts;
    
    // Missing IDs
    $missingIds = $pdo->query("
        SELECT 
            SUM(CASE WHEN tmdb_id IS NULL THEN 1 ELSE 0 END) as missing_tmdb,
            SUM(CASE WHEN imdb_id IS NULL OR imdb_id = '' THEN 1 ELSE 0 END) as missing_imdb
        FROM movies
    ")->fetch(PDO::FETCH_ASSOC);
    $results['missing_ids'] = $missingIds;
    
    // Missing ratings
    $missingRatings = $pdo->query("
        SELECT 
            SUM(CASE WHEN imdb_rating IS NULL THEN 1 ELSE 0 END) as missing_imdb_rating,
            SUM(CASE WHEN tmdb_rating IS NULL THEN 1 ELSE 0 END) as missing_tmdb_rating
        FROM movies
    ")->fetch(PDO::FETCH_ASSOC);
    $results['missing_ratings'] = $missingRatings;
    
    // Trailer status
    $trailerStatus = $pdo->query("
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active,
            SUM(CASE WHEN error_count > 0 THEN 1 ELSE 0 END) as with_errors
        FROM trailers
    ")->fetch(PDO::FETCH_ASSOC);
    $results['trailer_status'] = $trailerStatus;
    
    // Streaming coverage
    $streamingCoverage = $pdo->query("
        SELECT 
            (SELECT COUNT(*) FROM streaming_platforms) as total_platforms,
            (SELECT COUNT(DISTINCT movie_id) FROM movie_streaming_platforms WHERE is_available = 1) as movies_with_platforms
    ")->fetch(PDO::FETCH_ASSOC);
    $results['streaming_coverage'] = $streamingCoverage;
    
    // Coverage percentage
    $totalMovies = $counts['total'];
    $results['streaming_coverage']['coverage_percentage'] = $totalMovies > 0 
        ? round(($streamingCoverage['movies_with_platforms'] / $totalMovies) * 100, 2) 
        : 0;
    
    return $results;
}

function fixMissingIds($pdo, $apiKey, $limit) {
    $results = ['processed' => 0, 'fixed' => 0, 'errors' => 0, 'details' => []];
    
    $movies = $pdo->prepare("SELECT id, title, type, release_year FROM movies WHERE tmdb_id IS NULL ORDER BY release_year DESC LIMIT ?");
    $movies->execute([$limit]);
    
    while ($movie = $movies->fetch(PDO::FETCH_ASSOC)) {
        $results['processed']++;
        
        try {
            $searchType = ($movie['type'] == 'tv' || $movie['type'] == 'tv_series') ? 'tv' : 'movie';
            $yearParam = $searchType == 'tv' ? 'first_air_date_year' : 'year';
            
            $url = "https://api.themoviedb.org/3/search/{$searchType}?api_key={$apiKey}&query=" . urlencode($movie['title']) . "&{$yearParam}={$movie['release_year']}";
            
            $response = file_get_contents($url);
            $data = json_decode($response, true);
            
            if (!empty($data['results'])) {
                $tmdbId = $data['results'][0]['id'];
                
                // Get IMDB ID
                $externalUrl = "https://api.themoviedb.org/3/{$searchType}/{$tmdbId}/external_ids?api_key={$apiKey}";
                $externalResponse = file_get_contents($externalUrl);
                $externalData = json_decode($externalResponse, true);
                $imdbId = $externalData['imdb_id'] ?? null;
                
                // Update
                $update = $pdo->prepare("UPDATE movies SET tmdb_id = ?, imdb_id = ? WHERE id = ?");
                $update->execute([$tmdbId, $imdbId, $movie['id']]);
                
                $results['fixed']++;
                $results['details'][] = [
                    'id' => $movie['id'],
                    'title' => $movie['title'],
                    'tmdb_id' => $tmdbId,
                    'imdb_id' => $imdbId,
                    'status' => 'fixed'
                ];
            } else {
                $results['errors']++;
                $results['details'][] = [
                    'id' => $movie['id'],
                    'title' => $movie['title'],
                    'status' => 'not_found'
                ];
            }
            
            usleep(250000); // Rate limit
            
        } catch (Exception $e) {
            $results['errors']++;
            $results['details'][] = [
                'id' => $movie['id'],
                'title' => $movie['title'],
                'status' => 'error',
                'error' => $e->getMessage()
            ];
        }
    }
    
    return $results;
}

function syncTMDBMetadata($pdo, $apiKey, $limit) {
    $results = ['processed' => 0, 'synced' => 0, 'errors' => 0];
    
    $movies = $pdo->prepare("
        SELECT id, title, type, tmdb_id 
        FROM movies 
        WHERE tmdb_id IS NOT NULL 
        AND (metadata_sync_status = 'pending' OR metadata_sync_status IS NULL)
        ORDER BY id 
        LIMIT ?
    ");
    $movies->execute([$limit]);
    
    while ($movie = $movies->fetch(PDO::FETCH_ASSOC)) {
        $results['processed']++;
        
        try {
            $endpoint = ($movie['type'] == 'tv' || $movie['type'] == 'tv_series') ? 'tv' : 'movie';
            $url = "https://api.themoviedb.org/3/{$endpoint}/{$movie['tmdb_id']}?api_key={$apiKey}";
            
            $response = file_get_contents($url);
            $data = json_decode($response, true);
            
            if (!empty($data['id'])) {
                $update = $pdo->prepare("
                    UPDATE movies SET
                        description = ?,
                        tmdb_rating = ?,
                        tmdb_votes = ?,
                        runtime_minutes = ?,
                        tagline = ?,
                        poster_url = ?,
                        backdrop_url = ?,
                        status = ?,
                        original_language = ?,
                        metadata_sync_status = 'complete',
                        last_metadata_sync = NOW()
                    WHERE id = ?
                ");
                
                $update->execute([
                    $data['overview'] ?? null,
                    $data['vote_average'] ?? null,
                    $data['vote_count'] ?? null,
                    $data['runtime'] ?? $data['episode_run_time'][0] ?? null,
                    $data['tagline'] ?? null,
                    $data['poster_path'] ? 'https://image.tmdb.org/t/p/w500' . $data['poster_path'] : null,
                    $data['backdrop_path'] ? 'https://image.tmdb.org/t/p/original' . $data['backdrop_path'] : null,
                    $data['status'] ?? null,
                    $data['original_language'] ?? null,
                    $movie['id']
                ]);
                
                $results['synced']++;
            }
            
            usleep(250000);
            
        } catch (Exception $e) {
            $results['errors']++;
            $pdo->prepare("UPDATE movies SET metadata_sync_status = 'error' WHERE id = ?")
                ->execute([$movie['id']]);
        }
    }
    
    return $results;
}

function fixRatings($pdo, $apiKey, $limit) {
    $results = ['processed' => 0, 'fixed' => 0, 'errors' => 0];
    
    $movies = $pdo->prepare("
        SELECT id, imdb_id 
        FROM movies 
        WHERE imdb_id IS NOT NULL AND imdb_id != '' AND imdb_rating IS NULL
        ORDER BY id 
        LIMIT ?
    ");
    $movies->execute([$limit]);
    
    while ($movie = $movies->fetch(PDO::FETCH_ASSOC)) {
        $results['processed']++;
        
        try {
            $url = "https://www.omdbapi.com/?i={$movie['imdb_id']}&apikey={$apiKey}";
            $response = file_get_contents($url);
            $data = json_decode($response, true);
            
            if ($data['Response'] == 'True') {
                $imdbRating = ($data['imdbRating'] && $data['imdbRating'] != 'N/A') ? floatval($data['imdbRating']) : null;
                $imdbVotes = $data['imdbVotes'] ? intval(str_replace(',', '', $data['imdbVotes'])) : null;
                
                $metacritic = null;
                $rtRating = null;
                
                if (!empty($data['Ratings'])) {
                    foreach ($data['Ratings'] as $rating) {
                        if ($rating['Source'] == 'Metacritic') {
                            $metacritic = intval(explode('/', $rating['Value'])[0]);
                        } elseif ($rating['Source'] == 'Rotten Tomatoes') {
                            $rtRating = intval(str_replace('%', '', $rating['Value']));
                        }
                    }
                }
                
                $update = $pdo->prepare("
                    UPDATE movies SET 
                        imdb_rating = ?, 
                        imdb_votes = ?,
                        metacritic_rating = ?,
                        rotten_tomatoes_rating = ?
                    WHERE id = ?
                ");
                $update->execute([$imdbRating, $imdbVotes, $metacritic, $rtRating, $movie['id']]);
                
                $results['fixed']++;
            }
            
            usleep(100000);
            
        } catch (Exception $e) {
            $results['errors']++;
        }
    }
    
    return $results;
}

function updateStreamingAvailability($pdo, $apiKey, $region, $limit) {
    $results = ['processed' => 0, 'updated' => 0, 'errors' => 0];
    
    $movies = $pdo->prepare("
        SELECT m.id, m.tmdb_id, m.type
        FROM movies m
        LEFT JOIN movie_streaming_platforms msp ON m.id = msp.movie_id AND msp.region = ?
        WHERE m.tmdb_id IS NOT NULL
        GROUP BY m.id
        HAVING MAX(msp.last_checked) IS NULL OR MAX(msp.last_checked) < DATE_SUB(NOW(), INTERVAL 7 DAY)
        ORDER BY m.id
        LIMIT ?
    ");
    $movies->execute([$region, $limit]);
    
    while ($movie = $movies->fetch(PDO::FETCH_ASSOC)) {
        $results['processed']++;
        
        try {
            $endpoint = ($movie['type'] == 'tv' || $movie['type'] == 'tv_series') ? 'tv' : 'movie';
            $url = "https://api.themoviedb.org/3/{$endpoint}/{$movie['tmdb_id']}/watch/providers?api_key={$apiKey}";
            
            $response = file_get_contents($url);
            $data = json_decode($response, true);
            
            if (!empty($data['results'][$region])) {
                $providers = $data['results'][$region];
                $updated = false;
                
                // Process flatrate (subscription)
                if (!empty($providers['flatrate'])) {
                    foreach ($providers['flatrate'] as $provider) {
                        upsertProvider($pdo, $movie['id'], $provider, 'subscription', $region);
                        $updated = true;
                    }
                }
                
                if ($updated) {
                    $results['updated']++;
                }
            }
            
            usleep(250000);
            
        } catch (Exception $e) {
            $results['errors']++;
        }
    }
    
    return $results;
}

function upsertProvider($pdo, $movieId, $providerData, $type, $region) {
    $providerName = strtolower(preg_replace('/[^a-z0-9]/', '_', $providerData['provider_name']));
    $displayName = $providerData['provider_name'];
    
    // Get or create platform
    $platform = $pdo->prepare("SELECT id FROM streaming_platforms WHERE name = ?");
    $platform->execute([$providerName]);
    $platformId = $platform->fetchColumn();
    
    if (!$platformId) {
        $insert = $pdo->prepare("INSERT INTO streaming_platforms (name, display_name, region) VALUES (?, ?, ?)");
        $insert->execute([$providerName, $displayName, $region]);
        $platformId = $pdo->lastInsertId();
    }
    
    // Insert availability
    $upsert = $pdo->prepare("
        INSERT INTO movie_streaming_platforms 
        (movie_id, platform_id, availability_type, region, last_checked, is_available)
        VALUES (?, ?, ?, ?, NOW(), 1)
        ON DUPLICATE KEY UPDATE
        last_checked = NOW(),
        is_available = 1
    ");
    $upsert->execute([$movieId, $platformId, $type, $region]);
}

function generateFullReport($pdo) {
    return [
        'generated_at' => date('Y-m-d H:i:s'),
        'integrity' => runIntegrityCheck($pdo),
        'recommendations' => [
            'Run fix_ids to find missing TMDB IDs',
            'Run sync_metadata to update movie details',
            'Run update_streaming to check platform availability',
            'Run fix_ratings to fetch IMDB ratings'
        ]
    ];
}
