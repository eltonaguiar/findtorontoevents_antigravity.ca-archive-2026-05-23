<?php
/**
 * Freestyle Search API — TMDB + YouTube
 * Searches TMDB for movies/TV or YouTube for videos
 * Compatible with PHP 5.3+
 */

header('Content-Type: application/json');
header('Access-Control-Allow-Origin: *');
header('Access-Control-Allow-Methods: GET');

$TMDB_V3_KEY = '6dc4a9654d9748dd8174139240889d6';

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

function searchYouTube($query) {
    $pipedInstances = array(
        'https://pipedapi.kavin.rocks',
        'https://pipedapi.adminforge.de',
        'https://api.piped.projectsegfault.com'
    );

    foreach ($pipedInstances as $baseUrl) {
        $url = $baseUrl . '/search?q=' . urlencode($query) . '&filter=videos';

        $ctx = stream_context_create(array(
            'http' => array(
                'timeout' => 8,
                'header' => "User-Agent: MovieShows/1.0\r\n",
                'ignore_errors' => true
            )
        ));

        $response = @file_get_contents($url, false, $ctx);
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

    // Fallback: try Invidious API
    $invidiousInstances = array(
        'https://inv.nadeko.net',
        'https://invidious.fdn.fr',
        'https://vid.puffyan.us'
    );

    foreach ($invidiousInstances as $baseUrl) {
        $url = $baseUrl . '/api/v1/search?q=' . urlencode($query) . '&type=video';

        $ctx = stream_context_create(array(
            'http' => array(
                'timeout' => 8,
                'header' => "User-Agent: MovieShows/1.0\r\n",
                'ignore_errors' => true
            )
        ));

        $response = @file_get_contents($url, false, $ctx);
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
        'error' => 'YouTube Search unavailable. Try again later.',
        'results' => array()
    );
}

function searchTMDB($query, $type) {
    global $TMDB_V3_KEY;

    $searchType = ($type === 'movie') ? 'movie' : (($type === 'tv') ? 'tv' : 'multi');
    $url = 'https://api.themoviedb.org/3/search/' . $searchType . '?api_key=' . $TMDB_V3_KEY . '&query=' . urlencode($query) . '&language=en-US&page=1';

    $ctx = stream_context_create(array(
        'http' => array(
            'timeout' => 10,
            'header' => "User-Agent: MovieShows/1.0\r\nAccept: application/json\r\n",
            'ignore_errors' => true
        )
    ));

    $response = @file_get_contents($url, false, $ctx);
    if ($response === false) {
        return array('success' => false, 'error' => 'TMDB API unavailable');
    }

    $data = json_decode($response, true);
    if (!$data || !isset($data['results'])) {
        return array('success' => false, 'error' => 'Invalid TMDB response');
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

        $videosResp = @file_get_contents($videosUrl, false, $ctx);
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
        $voteAvg = isset($item['vote_average']) ? round($item['vote_average'], 1) : null;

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
