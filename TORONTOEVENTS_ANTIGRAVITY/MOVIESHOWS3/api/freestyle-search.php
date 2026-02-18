<?php
/**
 * Freestyle Search API — TMDB + YouTube
 * Uses cURL for outbound HTTP (file_get_contents blocked on this host)
 * Compatible with PHP 5.2+
 */

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET');

$TMDB_V3_KEY = '6dc4a9654d9748dd817413924088c9d6';

$query = isset($_GET['q']) ? trim($_GET['q']) : '';
$type = isset($_GET['type']) ? $_GET['type'] : 'multi';

if (empty($query)) {
    echo json_encode(array('success' => false, 'error' => 'Search query is required'));
    exit;
}

if ($type === 'youtube') {
    $result = searchYouTube($query);
} else {
    $result = searchTMDB($query, $type);
}

echo json_encode($result);

function curlGet($url, $timeout = 10) {
    if (!function_exists('curl_init')) {
        return false;
    }
    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, $url);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_TIMEOUT, $timeout);
    curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, 5);
    curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
    curl_setopt($ch, CURLOPT_USERAGENT, 'MovieShows/1.0');
    curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, false);
    $response = curl_exec($ch);
    $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    if ($httpCode >= 200 && $httpCode < 400) {
        return $response;
    }
    return false;
}

function searchYouTube($query) {
    // Try Piped API instances (YouTube frontend, no API key needed)
    $instances = array(
        'https://pipedapi.kavin.rocks',
        'https://pipedapi.adminforge.de',
        'https://api.piped.projectsegfault.com'
    );

    foreach ($instances as $baseUrl) {
        $url = $baseUrl . '/search?q=' . urlencode($query) . '&filter=videos';
        $response = curlGet($url, 8);
        if ($response === false) continue;

        $data = json_decode($response, true);
        if (!$data || !isset($data['items'])) continue;

        $results = array();
        $items = array_slice($data['items'], 0, 20);
        foreach ($items as $item) {
            if (!isset($item['url'])) continue;

            $videoId = '';
            if (preg_match('/[?&]v=([a-zA-Z0-9_-]{11})/', $item['url'], $matches)) {
                $videoId = $matches[1];
            }
            if (empty($videoId) && isset($item['thumbnail'])) {
                if (preg_match('/\/vi\/([a-zA-Z0-9_-]{11})\//', $item['thumbnail'], $matches)) {
                    $videoId = $matches[1];
                }
            }
            if (empty($videoId)) continue;

            $duration = '';
            if (isset($item['duration']) && $item['duration'] > 0) {
                $mins = floor($item['duration'] / 60);
                $secs = $item['duration'] % 60;
                $duration = $mins . ':' . str_pad($secs, 2, '0', STR_PAD_LEFT);
            }

            $results[] = array(
                'title' => isset($item['title']) ? $item['title'] : 'Untitled',
                'description' => isset($item['shortDescription']) ? $item['shortDescription'] : (isset($item['uploaderName']) ? $item['uploaderName'] : ''),
                'trailer_id' => $videoId,
                'thumbnail' => 'https://img.youtube.com/vi/' . $videoId . '/hqdefault.jpg',
                '_isYouTube' => true,
                '_channel' => isset($item['uploaderName']) ? $item['uploaderName'] : '',
                '_duration' => $duration,
                '_views' => isset($item['views']) ? number_format($item['views']) . ' views' : ''
            );
        }

        if (count($results) > 0) {
            return array(
                'success' => true,
                'results' => $results,
                'total_results' => count($results),
                'source' => 'youtube'
            );
        }
    }

    // Fallback: Invidious API
    $invInstances = array(
        'https://inv.nadeko.net',
        'https://invidious.fdn.fr',
        'https://vid.puffyan.us'
    );

    foreach ($invInstances as $baseUrl) {
        $url = $baseUrl . '/api/v1/search?q=' . urlencode($query) . '&type=video';
        $response = curlGet($url, 8);
        if ($response === false) continue;

        $data = json_decode($response, true);
        if (!$data || !is_array($data)) continue;

        $results = array();
        $items = array_slice($data, 0, 20);
        foreach ($items as $item) {
            if (!isset($item['videoId'])) continue;

            $duration = '';
            if (isset($item['lengthSeconds']) && $item['lengthSeconds'] > 0) {
                $mins = floor($item['lengthSeconds'] / 60);
                $secs = $item['lengthSeconds'] % 60;
                $duration = $mins . ':' . str_pad($secs, 2, '0', STR_PAD_LEFT);
            }

            $results[] = array(
                'title' => isset($item['title']) ? $item['title'] : 'Untitled',
                'description' => isset($item['description']) ? $item['description'] : (isset($item['author']) ? $item['author'] : ''),
                'trailer_id' => $item['videoId'],
                'thumbnail' => 'https://img.youtube.com/vi/' . $item['videoId'] . '/hqdefault.jpg',
                '_isYouTube' => true,
                '_channel' => isset($item['author']) ? $item['author'] : '',
                '_duration' => $duration,
                '_views' => isset($item['viewCount']) ? number_format($item['viewCount']) . ' views' : ''
            );
        }

        if (count($results) > 0) {
            return array(
                'success' => true,
                'results' => $results,
                'total_results' => count($results),
                'source' => 'youtube'
            );
        }
    }

    return array(
        'success' => false,
        'error' => 'YouTube search is temporarily unavailable. External APIs could not be reached from this server.',
        'results' => array()
    );
}

function searchTMDB($query, $type) {
    global $TMDB_V3_KEY;

    $searchType = ($type === 'movie') ? 'movie' : (($type === 'tv') ? 'tv' : 'multi');
    $url = 'https://api.themoviedb.org/3/search/' . $searchType . '?api_key=' . $TMDB_V3_KEY . '&query=' . urlencode($query) . '&language=en-US&page=1';

    $response = curlGet($url, 10);
    if ($response === false) {
        return array('success' => false, 'error' => 'TMDB API unavailable. External requests may be blocked on this host.');
    }

    $data = json_decode($response, true);
    if (!$data || !isset($data['results'])) {
        return array('success' => false, 'error' => 'Invalid TMDB response: ' . substr($response, 0, 100));
    }

    $results = array();
    $items = array_slice($data['results'], 0, 20);
    foreach ($items as $item) {
        $mediaType = isset($item['media_type']) ? $item['media_type'] : $type;
        if ($mediaType === 'person') continue;

        $title = isset($item['title']) ? $item['title'] : (isset($item['name']) ? $item['name'] : 'Untitled');
        $releaseDate = isset($item['release_date']) ? $item['release_date'] : (isset($item['first_air_date']) ? $item['first_air_date'] : '');
        $year = $releaseDate ? substr($releaseDate, 0, 4) : '';

        // Get trailer from TMDB videos endpoint
        $trailerId = '';
        $tmdbId = $item['id'];
        $videoType = ($mediaType === 'tv') ? 'tv' : 'movie';
        $videosUrl = 'https://api.themoviedb.org/3/' . $videoType . '/' . $tmdbId . '/videos?api_key=' . $TMDB_V3_KEY . '&language=en-US';

        $videosResp = curlGet($videosUrl, 5);
        if ($videosResp) {
            $videosData = json_decode($videosResp, true);
            if (isset($videosData['results'])) {
                foreach ($videosData['results'] as $video) {
                    if ($video['site'] === 'YouTube' && in_array($video['type'], array('Trailer', 'Teaser', 'Clip'))) {
                        $trailerId = $video['key'];
                        break;
                    }
                }
            }
        }

        $thumbnail = !empty($item['poster_path']) ? 'https://image.tmdb.org/t/p/w300' . $item['poster_path'] : '';
        $backdrop = !empty($item['backdrop_path']) ? 'https://image.tmdb.org/t/p/w780' . $item['backdrop_path'] : '';
        $overview = isset($item['overview']) ? substr($item['overview'], 0, 200) : '';
        $voteAvg = !empty($item['vote_average']) ? round($item['vote_average'], 1) : null;

        $results[] = array(
            'title' => $title,
            'type' => $mediaType === 'tv' ? 'tv' : 'movie',
            'description' => $overview,
            'release_year' => $year,
            'imdb_rating' => $voteAvg,
            'tmdb_id' => $tmdbId,
            'trailer_id' => $trailerId,
            'thumbnail' => $trailerId ? 'https://img.youtube.com/vi/' . $trailerId . '/hqdefault.jpg' : $thumbnail,
            'backdrop' => $backdrop,
            'genre' => '',
            '_isYouTube' => false
        );
    }

    $totalResults = isset($data['total_results']) ? $data['total_results'] : count($results);

    return array(
        'success' => true,
        'results' => $results,
        'total_results' => $totalResults,
        'source' => 'tmdb'
    );
}
?>
