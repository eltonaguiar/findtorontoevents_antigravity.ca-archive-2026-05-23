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

// Detect current domain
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

// Use redirect URIs already registered in Google Console — NO new registrations needed.
// Per-domain URIs (both registered in Google Console):
//   https://findtorontoevents.ca/favcreators/api/google_callback.php
//   https://tdotevent.ca/favcreators/api/google_callback.php
$redirect_uri = 'https://' . $current_host . '/favcreators/api/google_callback.php';

// response_mode=form_post: Google returns an auto-submitting POST form with ONLY
// code + state. NO scope=https://... URLs in the POST body.
// This bypasses Atomicorp WAF rule 340162 (RFI detection on URL-containing params).
// openid scope enables OIDC form_post support.
$params = array(
    'client_id' => $client_id,
    'redirect_uri' => $redirect_uri,
    'response_type' => 'code',
    'response_mode' => 'form_post',
    'scope' => 'openid email profile',
    'access_type' => 'online',
    'state' => $current_host . ':' . $return_to
);

// Redirect to Google
$url = 'https://accounts.google.com/o/oauth2/v2/auth?' . http_build_query($params);
if (!headers_sent()) {
    header("Location: $url");
    exit;
}
echo '<!DOCTYPE html><html><head><meta http-equiv="refresh" content="0;url=' . htmlspecialchars($url) . '"></head><body>Redirecting to Google sign-in… <a href="' . htmlspecialchars($url) . '">Continue</a></body></html>';
exit;
?>
