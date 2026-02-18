<?php
/**
 * Freestyle Search API — TMDB + YouTube
 * Searches TMDB for movies/TV or YouTube for videos
 */

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET');

// TMDB API — free read access token (v3)
$TMDB_API_KEY = 'eyJhbGciOiJIUzI1NiJ9.eyJhdWQiOiI2ZGM0YTk2NTRkOTc0OGRkODE3NDEzOTI0MDhjODlkNiIsIm5iZiI6MTczOTkwNjE1NC40MDksInN1YiI6IjY3YjUzMjhhYTkyODRjYTU5MWY5NDU0MCIsInNjb3BlcyI6WyJhcGlfcmVhZCJdLCJ2ZXJzaW9uIjoxfQ.placeholder';
$TMDB_V3_KEY = '6dc4a9654d9748dd8174139240889d6'; // v3 key

$query = isset($_GET['q']) ? trim($_GET['q']) : '';
$type = isset($_GET['type']) ? $_GET['type'] : 'multi';

if (empty($query)) {
    echo json_encode(['success' => false, 'error' => 'Search query is required']);
    exit;
}

if ($type === 'youtube') {
    // YouTube search via Piped API (free, no API key needed)
    $result = searchYouTube($query);
} else {
    // TMDB search
    $result = searchTMDB($query, $type);
}

echo json_encode($result);

function searchYouTube($query) {
    // Try multiple Piped instances for reliability
    $pipedInstances = [
        'https://pipedapi.kavin.rocks',
        'https://pipedapi.adminforge.de',
        'https://api.piped.projectsegfault.com'
    ];

    foreach ($pipedInstances as $baseUrl) {
        $url = $baseUrl . '/search?q=' . urlencode($query) . '&filter=videos';

        $ctx = stream_context_create([
            'http' => [
                'timeout' => 8,
                'header' => "User-Agent: MovieShows/1.0\r\n"
            ]
        ]);

        $response = @file_get_contents($url, false, $ctx);
        if ($response === false) continue;

        $data = json_decode($response, true);
        if (!$data || !isset($data['items'])) continue;

        $results = [];
        foreach (array_slice($data['items'], 0, 20) as $item) {
            if (!isset($item['url'])) continue;

            // Extract video ID from /watch?v=XXXX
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

            // Format duration
            $duration = '';
            if (isset($item['duration']) && $item['duration'] > 0) {
                $mins = floor($item['duration'] / 60);
                $secs = $item['duration'] % 60;
                $duration = $mins . ':' . str_pad($secs, 2, '0', STR_PAD_LEFT);
            }

            $results[] = [
                'title' => $item['title'] ?? 'Untitled',
                'description' => $item['shortDescription'] ?? ($item['uploaderName'] ?? ''),
                'trailer_id' => $videoId,
                'thumbnail' => 'https://img.youtube.com/vi/' . $videoId . '/hqdefault.jpg',
                '_isYouTube' => true,
                '_channel' => $item['uploaderName'] ?? '',
                '_duration' => $duration,
                '_views' => isset($item['views']) ? number_format($item['views']) . ' views' : ''
            ];
        }

        if (count($results) > 0) {
            return [
                'success' => true,
                'results' => $results,
                'total_results' => count($results),
                'source' => 'youtube'
            ];
        }
    }

    // Fallback: try Invidious API
    $invidiousInstances = [
        'https://inv.nadeko.net',
        'https://invidious.fdn.fr',
        'https://vid.puffyan.us'
    ];

    foreach ($invidiousInstances as $baseUrl) {
        $url = $baseUrl . '/api/v1/search?q=' . urlencode($query) . '&type=video';

        $ctx = stream_context_create([
            'http' => [
                'timeout' => 8,
                'header' => "User-Agent: MovieShows/1.0\r\n"
            ]
        ]);

        $response = @file_get_contents($url, false, $ctx);
        if ($response === false) continue;

        $data = json_decode($response, true);
        if (!$data || !is_array($data)) continue;

        $results = [];
        foreach (array_slice($data, 0, 20) as $item) {
            if (!isset($item['videoId'])) continue;

            $duration = '';
            if (isset($item['lengthSeconds']) && $item['lengthSeconds'] > 0) {
                $mins = floor($item['lengthSeconds'] / 60);
                $secs = $item['lengthSeconds'] % 60;
                $duration = $mins . ':' . str_pad($secs, 2, '0', STR_PAD_LEFT);
            }

            $results[] = [
                'title' => $item['title'] ?? 'Untitled',
                'description' => $item['description'] ?? ($item['author'] ?? ''),
                'trailer_id' => $item['videoId'],
                'thumbnail' => 'https://img.youtube.com/vi/' . $item['videoId'] . '/hqdefault.jpg',
                '_isYouTube' => true,
                '_channel' => $item['author'] ?? '',
                '_duration' => $duration,
                '_views' => isset($item['viewCount']) ? number_format($item['viewCount']) . ' views' : ''
            ];
        }

        if (count($results) > 0) {
            return [
                'success' => true,
                'results' => $results,
                'total_results' => count($results),
                'source' => 'youtube'
            ];
        }
    }

    return [
        'success' => false,
        'error' => 'YouTube Search unavailable. Try again later.',
        'results' => []
    ];
}

function searchTMDB($query, $type) {
    global $TMDB_V3_KEY;

    // TMDB v3 API search
    $searchType = ($type === 'movie') ? 'movie' : (($type === 'tv') ? 'tv' : 'multi');
    $url = 'https://api.themoviedb.org/3/search/' . $searchType . '?api_key=' . $TMDB_V3_KEY . '&query=' . urlencode($query) . '&language=en-US&page=1';

    $ctx = stream_context_create([
        'http' => [
            'timeout' => 10,
            'header' => "User-Agent: MovieShows/1.0\r\nAccept: application/json\r\n"
        ]
    ]);

    $response = @file_get_contents($url, false, $ctx);
    if ($response === false) {
        return ['success' => false, 'error' => 'TMDB API unavailable'];
    }

    $data = json_decode($response, true);
    if (!$data || !isset($data['results'])) {
        return ['success' => false, 'error' => 'Invalid TMDB response'];
    }

    $results = [];
    foreach (array_slice($data['results'], 0, 20) as $item) {
        $mediaType = $item['media_type'] ?? $type;
        if ($mediaType === 'person') continue;

        $title = $item['title'] ?? $item['name'] ?? 'Untitled';
        $releaseDate = $item['release_date'] ?? $item['first_air_date'] ?? '';
        $year = $releaseDate ? substr($releaseDate, 0, 4) : '';

        // Get trailer from TMDB videos endpoint
        $trailerId = '';
        $tmdbId = $item['id'];
        $videoType = ($mediaType === 'tv') ? 'tv' : 'movie';
        $videosUrl = 'https://api.themoviedb.org/3/' . $videoType . '/' . $tmdbId . '/videos?api_key=' . $TMDB_V3_KEY . '&language=en-US';

        $videosResp = @file_get_contents($videosUrl, false, $ctx);
        if ($videosResp) {
            $videosData = json_decode($videosResp, true);
            if (isset($videosData['results'])) {
                foreach ($videosData['results'] as $video) {
                    if ($video['site'] === 'YouTube' && in_array($video['type'], ['Trailer', 'Teaser', 'Clip'])) {
                        $trailerId = $video['key'];
                        break;
                    }
                }
            }
        }

        $thumbnail = $item['poster_path'] ? 'https://image.tmdb.org/t/p/w300' . $item['poster_path'] : '';
        $backdrop = $item['backdrop_path'] ? 'https://image.tmdb.org/t/p/w780' . $item['backdrop_path'] : '';

        $results[] = [
            'title' => $title,
            'type' => $mediaType === 'tv' ? 'tv' : 'movie',
            'description' => substr($item['overview'] ?? '', 0, 200),
            'release_year' => $year,
            'imdb_rating' => $item['vote_average'] ? round($item['vote_average'], 1) : null,
            'tmdb_id' => $tmdbId,
            'trailer_id' => $trailerId,
            'thumbnail' => $trailerId ? 'https://img.youtube.com/vi/' . $trailerId . '/hqdefault.jpg' : $thumbnail,
            'backdrop' => $backdrop,
            'genre' => '',
            '_isYouTube' => false
        ];
    }

    return [
        'success' => true,
        'results' => $results,
        'total_results' => $data['total_results'] ?? count($results),
        'source' => 'tmdb'
    ];
}
?>
