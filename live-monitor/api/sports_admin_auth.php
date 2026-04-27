<?php
/**
 * Shared admin-auth + audit-log helper for sports_*.php endpoints.
 *
 * PHP 5.2 compatible (no ??, no [], no arrow fns).
 *
 * 2026-04-27: extracted to fix CWE-598 (credentials in URL query string).
 * Previously every callsite read the admin key from $_GET['key'], which
 * leaks the secret into:
 *   - 50webs Apache access.log (every GET URL is logged in full)
 *   - upstream proxies / CDNs
 *   - browser history
 *   - the `Referer` header of any outbound link from a page that embeds
 *     the URL
 *
 * Resolution order (most secure first):
 *   1. HTTP header `X-Admin-Key` (preferred — never appears in URL or logs)
 *   2. POST body `key`           (acceptable — body is not logged by default)
 *   3. GET query string `key`    (DEPRECATED — logged with a WARN line)
 *
 * Migration plan:
 *   Phase 1 (this PR): all three sources accepted; GET use logs a deprecation
 *                      warning so we can grep apache error_log for the last
 *                      callers and migrate them.
 *   Phase 2 (later):   GET path returns 410 Gone. Drop after at least one
 *                      full release cycle of the admin tooling.
 */

if (!function_exists('sports_admin_resolve_key')) {

/**
 * Read the admin auth key from the most secure available source.
 *
 * @return array{key: string, source: string}
 *         source is one of: "header", "post", "get", "none".
 */
function sports_admin_resolve_key() {
    // 1. Header (X-Admin-Key) — preferred path
    $hdr_key = '';
    if (isset($_SERVER['HTTP_X_ADMIN_KEY'])) {
        $hdr_key = (string)$_SERVER['HTTP_X_ADMIN_KEY'];
    }
    if ($hdr_key !== '') {
        return array('key' => $hdr_key, 'source' => 'header');
    }
    // 2. POST body
    if (isset($_POST['key']) && (string)$_POST['key'] !== '') {
        return array('key' => (string)$_POST['key'], 'source' => 'post');
    }
    // 3. GET query string — deprecated, log it
    if (isset($_GET['key']) && (string)$_GET['key'] !== '') {
        $remote = isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : '?';
        $script = isset($_SERVER['SCRIPT_NAME']) ? $_SERVER['SCRIPT_NAME'] : '?';
        $action = '';
        if (isset($_GET['action'])) {
            $action = (string)$_GET['action'];
        } elseif (isset($_POST['action'])) {
            $action = (string)$_POST['action'];
        }
        @error_log(
            'DEPRECATED sports admin auth via $_GET[key] (CWE-598): script=' . $script .
            ' action=' . $action .
            ' remote=' . $remote
        );
        return array('key' => (string)$_GET['key'], 'source' => 'get');
    }
    return array('key' => '', 'source' => 'none');
}

/**
 * Append an audit-trail line to apache error_log on every successful
 * admin write. Apache's error_log is writable by the PHP user on 50webs
 * and is outside the webroot, satisfying the "audit log outside web root"
 * requirement called out in the 2026-04-27 code review.
 *
 * @param string $action Logical action name (e.g. "settle_picks").
 * @param string $key_source One of header/post/get.
 * @param array  $extras Optional extra fields to log (eg pick_id, sport).
 * @return void
 */
function sports_admin_audit_log($action, $key_source, $extras = null) {
    $remote = isset($_SERVER['REMOTE_ADDR']) ? $_SERVER['REMOTE_ADDR'] : '?';
    $ua = isset($_SERVER['HTTP_USER_AGENT']) ? substr((string)$_SERVER['HTTP_USER_AGENT'], 0, 80) : '?';
    $extra_str = '';
    if (is_array($extras)) {
        $parts = array();
        foreach ($extras as $k => $v) {
            // Keep PHP 5.2 happy — no scalar type hints; cast manually.
            if (is_scalar($v)) {
                $parts[] = $k . '=' . (string)$v;
            }
        }
        if (!empty($parts)) {
            $extra_str = ' ' . implode(' ', $parts);
        }
    }
    @error_log(
        'SPORTS_ADMIN_AUDIT action=' . $action .
        ' key_source=' . $key_source .
        ' remote=' . $remote .
        ' ua=' . $ua .
        $extra_str
    );
}

}  // end function_exists guard
