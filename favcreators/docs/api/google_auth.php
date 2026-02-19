<?php
// google_auth.php
// Initiates Google OAuth Flow (redirect to Google). No DB needed here.

// Load config file if it exists (for local credentials)
$config_file = dirname(__FILE__) . '/config.php';
if (file_exists($config_file)) {
    require_once $config_file;
}

// Load credentials from environment or config file
$client_id = getenv('GOOGLE_CLIENT_ID');
if (($client_id === false || $client_id === null || $client_id === '') && defined('GOOGLE_CLIENT_ID')) {
    $client_id = GOOGLE_CLIENT_ID;
}
if ($client_id === false || $client_id === null) {
    $client_id = '';
}

// Detect current domain so the landing page knows where to POST back
$current_host = isset($_SERVER['HTTP_HOST']) ? $_SERVER['HTTP_HOST'] : 'findtorontoevents.ca';
$allowed_hosts = array('findtorontoevents.ca', 'torontoevent.net', 'tdotevent.ca', 'www.findtorontoevents.ca', 'www.torontoevent.net', 'www.tdotevent.ca');
if (!in_array($current_host, $allowed_hosts)) {
    $current_host = 'findtorontoevents.ca';
}
$current_host = str_replace('www.', '', $current_host);
$return_to = isset($_GET['return_to']) ? $_GET['return_to'] : '/fc/';
$return_to = preg_replace('/[^a-zA-Z0-9\/\-_.]/', '', $return_to);
if ($return_to === '' || !isset($return_to[0]) || $return_to[0] !== '/') {
    $return_to = '/fc/';
}

// Static HTML landing page on the SAME 50webs host.
// Atomicorp mod_security rule 340162 blocks PHP files that receive URL-containing
// query params (Google sends scope=https://www.googleapis.com/... which triggers
// "Remote File Injection" detection). Static HTML files are NOT inspected by this rule.
// The HTML page extracts ONLY code+state, then form-POSTs them to google_callback.php.
// FIXED URI — one Google Console registration covers all domains.
// IMPORTANT: Register in Google Console as Authorized Redirect URI:
//   https://findtorontoevents.ca/fc/oauth.html
$redirect_uri = 'https://findtorontoevents.ca/fc/oauth.html';

$params = array(
    'client_id' => $client_id,
    'redirect_uri' => $redirect_uri,
    'response_type' => 'code',
    'scope' => 'email profile',
    'access_type' => 'online',
    'state' => $current_host . ':' . $return_to
);

// Redirect to Google
$url = 'https://accounts.google.com/o/oauth2/v2/auth?' . http_build_query($params);
if (!headers_sent()) {
    header("Location: $url");
    exit;
}
// Fallback if headers already sent (e.g. server sent something)
echo '<!DOCTYPE html><html><head><meta http-equiv="refresh" content="0;url=' . htmlspecialchars($url) . '"></head><body>Redirecting to Google sign-in… <a href="' . htmlspecialchars($url) . '">Continue</a></body></html>';
exit;
?>
