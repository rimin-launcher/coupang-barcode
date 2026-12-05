<?php
/**
 * PHP Backend API for 대전1 바코드 생성기 (dogd485.dothome.co.kr — v3.7)
 * Compatible with PHP 7.4 / 8.0 / 8.2 / 8.4 on Dothome Apache hosting.
 *
 * Routes (accessible via both /api/<route> with .htaccess AND api.php?route=<route> without .htaccess):
 *   GET  status
 *   GET  dict
 *   POST dict          (admin only: single upsert, bulk entries, replaceAll, clearAll, or deleteCode)
 *   POST dict/delete   (admin only: safe POST alternative to DELETE for WAF-restricted hosts)
 *   DELETE dict?code=  (admin only)
 *   GET  lookup?code=
 *   POST admin/login
 *   POST admin/logout
 */

@ini_set('display_errors', '0');
error_reporting(E_ALL & ~E_NOTICE & ~E_DEPRECATED);

define('APP_VERSION', '3.7');
define('ADMIN_COOKIE_NAME', 'dj1_admin_session');
define('ADMIN_SESSION_TTL_SEC', 60 * 60 * 24 * 7); // 7 days
define('PHP_FILE_GUARD', '<' . '?php http_response_code(403); exit; ?' . ">\n");
define('DATA_DIR', __DIR__ . '/data');
define('DICT_FILE', DATA_DIR . '/product_dict.php');
define('CACHE_FILE', DATA_DIR . '/lookup_cache.php');

/* -------------------------------------------------------------------------
 * Configuration Loader (ignores unedited placeholder text)
 * ------------------------------------------------------------------------- */
function loadAppConfig() {
    $cfg = array('FOOD_API_KEY' => '', 'ADMIN_PASSWORD' => '');
    $configPath = __DIR__ . '/config.php';
    if (is_file($configPath) && is_readable($configPath)) {
        $loaded = @include $configPath;
        if (is_array($loaded)) {
            $cfg = array_merge($cfg, $loaded);
        }
    }

    // Optional environment variable override (useful for local automated tests)
    $envFood = getenv('FOOD_API_KEY');
    if ($envFood !== false && trim($envFood) !== '') {
        $cfg['FOOD_API_KEY'] = trim($envFood);
    }
    $envAdmin = getenv('ADMIN_PASSWORD');
    if ($envAdmin !== false && trim($envAdmin) !== '') {
        $cfg['ADMIN_PASSWORD'] = trim($envAdmin);
    }

    $foodKey = is_string($cfg['FOOD_API_KEY']) ? trim($cfg['FOOD_API_KEY']) : '';
    $adminPw = is_string($cfg['ADMIN_PASSWORD']) ? trim($cfg['ADMIN_PASSWORD']) : '';

    if ($foodKey === '여기에_식약처_인증키_입력' || strpos($foodKey, '여기에_') === 0) {
        $foodKey = '';
    }
    if ($adminPw === '여기에_관리자_비밀번호_입력' || strpos($adminPw, '여기에_') === 0) {
        $adminPw = '';
    }

    return array(
        'FOOD_API_KEY' => $foodKey,
        'ADMIN_PASSWORD' => $adminPw,
    );
}

/* -------------------------------------------------------------------------
 * Response & String Helpers
 * ------------------------------------------------------------------------- */
function sendJson($body, $status = 200, $extraHeaders = array()) {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    foreach ($extraHeaders as $h) {
        header($h, false);
    }
    echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function cleanText($val) {
    if (!is_string($val)) return '';
    $s = preg_replace('/\s+/u', ' ', $val);
    return trim(is_string($s) ? $s : $val);
}

function normalizeCode($raw) {
    return is_string($raw) ? trim($raw) : '';
}

function utf8Slice($str, $maxLen) {
    if (function_exists('mb_substr')) {
        return mb_substr($str, 0, $maxLen, 'UTF-8');
    }
    return substr($str, 0, $maxLen);
}

function isHttpsRequest() {
    if (!empty($_SERVER['HTTPS']) && strtolower($_SERVER['HTTPS']) !== 'off') return true;
    if (isset($_SERVER['HTTP_X_FORWARDED_PROTO']) && strtolower($_SERVER['HTTP_X_FORWARDED_PROTO']) === 'https') return true;
    if (isset($_SERVER['SERVER_PORT']) && (string)$_SERVER['SERVER_PORT'] === '443') return true;
    return false;
}

function readJsonBody() {
    $raw = file_get_contents('php://input');
    if ($raw === false || trim($raw) === '') return null;
    $decoded = json_decode($raw, true);
    return is_array($decoded) ? $decoded : null;
}

/* -------------------------------------------------------------------------
 * HMAC-SHA256 Admin Session Auth
 * ------------------------------------------------------------------------- */
function base64UrlEncode($bytes) {
    return rtrim(strtr(base64_encode($bytes), '+/', '-_'), '=');
}

function base64UrlDecode($str) {
    $pad = strlen($str) % 4;
    if ($pad > 0) $str .= str_repeat('=', 4 - $pad);
    $out = base64_decode(strtr($str, '-_', '+/'), true);
    return $out === false ? '' : $out;
}

function hmacSign($secret, $data) {
    return hash_hmac('sha256', $data, 'dj1-admin-v1:' . $secret, true);
}

function createAdminToken($secret) {
    $payloadObj = array(
        'role' => 'admin',
        'exp' => (int)round(microtime(true) * 1000) + (ADMIN_SESSION_TTL_SEC * 1000),
    );
    $payload = base64UrlEncode(json_encode($payloadObj));
    $sig = base64UrlEncode(hmacSign($secret, $payload));
    return $payload . '.' . $sig;
}

function verifyAdminRequest($cfg) {
    $secret = $cfg['ADMIN_PASSWORD'];
    if ($secret === '') return false;
    $token = isset($_COOKIE[ADMIN_COOKIE_NAME]) ? trim((string)$_COOKIE[ADMIN_COOKIE_NAME]) : '';
    if ($token === '' || strpos($token, '.') === false) return false;
    $parts = explode('.', $token);
    if (count($parts) !== 2) return false;
    $payload = $parts[0];
    $sigB64 = $parts[1];
    if ($payload === '' || $sigB64 === '') return false;

    $expectedSig = hmacSign($secret, $payload);
    $actualSig = base64UrlDecode($sigB64);
    if ($actualSig === '' || !hash_equals($expectedSig, $actualSig)) return false;

    $payloadJson = base64UrlDecode($payload);
    $parsed = json_decode($payloadJson, true);
    if (!is_array($parsed)) return false;
    if (!isset($parsed['role']) || $parsed['role'] !== 'admin') return false;
    if (!isset($parsed['exp']) || !is_numeric($parsed['exp'])) return false;
    if ((int)round(microtime(true) * 1000) > (int)$parsed['exp']) return false;
    return true;
}

function buildAdminCookieHeader($token, $isHttps, $maxAgeSec) {
    $parts = array(
        ADMIN_COOKIE_NAME . '=' . $token,
        'Path=/',
        'HttpOnly',
        'SameSite=Lax',
        'Max-Age=' . (int)$maxAgeSec,
    );
    if ($isHttps) {
        $parts[] = 'Secure';
    }
    return 'Set-Cookie: ' . implode('; ', $parts);
}

/* -------------------------------------------------------------------------
 * PHP-Guarded JSON File Storage (Atomic flock)
 * ------------------------------------------------------------------------- */
function ensureDataDir() {
    if (!is_dir(DATA_DIR)) {
        @mkdir(DATA_DIR, 0755, true);
    }
    return is_dir(DATA_DIR);
}

function isStorageWritable() {
    ensureDataDir();
    if (is_file(DICT_FILE)) {
        return is_writable(DICT_FILE);
    }
    return is_dir(DATA_DIR) && is_writable(DATA_DIR);
}

function readGuardedJsonFile($path, $default) {
    if (!is_file($path) || !is_readable($path)) {
        return $default;
    }
    $fp = @fopen($path, 'rb');
    if (!$fp) return $default;
    $raw = '';
    if (@flock($fp, LOCK_SH)) {
        $raw = stream_get_contents($fp);
        @flock($fp, LOCK_UN);
    }
    fclose($fp);
    if (!is_string($raw) || $raw === '') return $default;

    // Strip leading PHP exit guard line
    $nlPos = strpos($raw, "\n");
    if (strpos($raw, '<' . '?php') === 0 && $nlPos !== false) {
        $raw = substr($raw, $nlPos + 1);
    }
    $decoded = json_decode(trim($raw), true);
    return is_array($decoded) ? $decoded : $default;
}

function writeGuardedJsonFile($path, $data) {
    if (!ensureDataDir()) return false;
    $fp = @fopen($path, 'c+b');
    if (!$fp) return false;
    $ok = false;
    if (@flock($fp, LOCK_EX)) {
        $json = json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT);
        if ($json !== false) {
            ftruncate($fp, 0);
            rewind($fp);
            $written = fwrite($fp, PHP_FILE_GUARD . $json . "\n");
            fflush($fp);
            $ok = ($written !== false);
        }
        @flock($fp, LOCK_UN);
    }
    fclose($fp);
    return $ok;
}

function readSharedDict() {
    $raw = readGuardedJsonFile(DICT_FILE, array('version' => 0, 'items' => array()));
    $items = (isset($raw['items']) && is_array($raw['items'])) ? $raw['items'] : array();
    $version = (isset($raw['version']) && is_numeric($raw['version'])) ? (int)$raw['version'] : 0;
    return array('version' => $version, 'items' => $items);
}

function writeSharedDict($items) {
    $payload = array(
        'version' => (int)round(microtime(true) * 1000),
        'items' => empty($items) ? new stdClass() : $items,
    );
    if (!writeGuardedJsonFile(DICT_FILE, $payload)) {
        return null;
    }
    return array(
        'version' => $payload['version'],
        'items' => $items,
    );
}

function lookupInSharedDict($items, $rawCode) {
    if (!is_array($items)) return null;
    $key = normalizeCode($rawCode);
    if ($key === '') return null;
    if (isset($items[$key]) && is_array($items[$key]) && !empty($items[$key]['name'])) {
        return array('code' => $key, 'entry' => $items[$key]);
    }
    $digits = preg_replace('/[\s-]+/', '', $key);
    if ($digits !== '' && isset($items[$digits]) && is_array($items[$digits]) && !empty($items[$digits]['name'])) {
        return array('code' => $digits, 'entry' => $items[$digits]);
    }
    return null;
}

function dictItemsForJson($items) {
    return empty($items) ? new stdClass() : $items;
}

/* -------------------------------------------------------------------------
 * External HTTP Fetch (cURL with file_get_contents fallback)
 * ------------------------------------------------------------------------- */
function httpFetchJson($url, $headers = array(), $timeoutSec = 5) {
    $allHeaders = array_merge(array('Accept: application/json'), $headers);

    if (function_exists('curl_init')) {
        $ch = curl_init($url);
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_FOLLOWLOCATION, true);
        curl_setopt($ch, CURLOPT_MAXREDIRS, 3);
        curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, min(3, $timeoutSec));
        curl_setopt($ch, CURLOPT_TIMEOUT, $timeoutSec);
        curl_setopt($ch, CURLOPT_HTTPHEADER, $allHeaders);
        curl_setopt($ch, CURLOPT_SSL_VERIFYPEER, true);
        curl_setopt($ch, CURLOPT_SSL_VERIFYHOST, 2);

        $body = curl_exec($ch);
        $errNo = curl_errno($ch);
        $errMsg = curl_error($ch);
        $status = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($errNo !== 0 || $body === false) {
            return array(
                'ok' => false,
                'status' => 0,
                'networkError' => true,
                'error' => $errMsg !== '' ? $errMsg : ('curl_err_' . $errNo),
                'data' => null,
            );
        }
        if ($status < 200 || $status >= 300) {
            return array('ok' => false, 'status' => $status, 'networkError' => false, 'data' => null);
        }
        $data = json_decode($body, true);
        return array('ok' => is_array($data), 'status' => $status, 'networkError' => false, 'data' => $data);
    }

    if (ini_get('allow_url_fopen')) {
        $ctx = stream_context_create(array(
            'http' => array(
                'method' => 'GET',
                'header' => implode("\r\n", $allHeaders) . "\r\n",
                'timeout' => $timeoutSec,
                'ignore_errors' => true,
            ),
        ));
        $body = @file_get_contents($url, false, $ctx);
        if ($body === false) {
            return array('ok' => false, 'status' => 0, 'networkError' => true, 'error' => 'fopen_failed', 'data' => null);
        }
        $data = json_decode($body, true);
        return array('ok' => is_array($data), 'status' => 200, 'networkError' => false, 'data' => $data);
    }

    return array('ok' => false, 'status' => 0, 'networkError' => true, 'error' => 'no_http_client', 'data' => null);
}

function lookupFoodSafetyKorea($code, $apiKey) {
    $encodedKey = rawurlencode($apiKey);
    $encodedCode = rawurlencode($code);
    $apiWarning = null;
    $networkFailed = false;

    // 1) C005: 식품의약품안전처 바코드연계제품정보
    $c005Url = "http://openapi.foodsafetykorea.go.kr/api/{$encodedKey}/C005/json/1/5/BAR_CD={$encodedCode}";
    $c005 = httpFetchJson($c005Url, array(), 5);
    if (!empty($c005['networkError'])) {
        $networkFailed = true;
    } elseif ($c005['ok'] && isset($c005['data']['C005'])) {
        $rows = isset($c005['data']['C005']['row']) ? $c005['data']['C005']['row'] : null;
        if (is_array($rows) && count($rows) > 0) {
            $chosen = $rows[0];
            foreach ($rows as $r) {
                if (isset($r['PRDLST_NM']) && cleanText($r['PRDLST_NM']) !== '') {
                    $chosen = $r;
                    break;
                }
            }
            $name = isset($chosen['PRDLST_NM']) ? cleanText($chosen['PRDLST_NM']) : '';
            if ($name !== '') {
                return array(
                    'found' => true,
                    'name' => $name,
                    'brand' => isset($chosen['BSSH_NM']) ? cleanText($chosen['BSSH_NM']) : '',
                    'category' => isset($chosen['PRDLST_DCNM']) ? cleanText($chosen['PRDLST_DCNM']) : '',
                    'source' => '식약처(C005)',
                );
            }
        }
        $resCode = isset($c005['data']['C005']['RESULT']['CODE']) ? $c005['data']['C005']['RESULT']['CODE'] : '';
        if ($resCode !== '' && $resCode !== 'INFO-000' && $resCode !== 'INFO-200') {
            $apiWarning = isset($c005['data']['C005']['RESULT']['MSG']) ? $c005['data']['C005']['RESULT']['MSG'] : $resCode;
        }
    } elseif ($c005['ok'] && isset($c005['data']['RESULT']['CODE'])) {
        $resCode = $c005['data']['RESULT']['CODE'];
        if ($resCode !== 'INFO-000' && $resCode !== 'INFO-200') {
            $apiWarning = isset($c005['data']['RESULT']['MSG']) ? $c005['data']['RESULT']['MSG'] : $resCode;
        }
    }

    // 2) I2570: 유통바코드 (보조 조회 — C005가 네트워크 차단되지 않았을 때만 시도)
    if (!$networkFailed) {
        $i2570Url = "http://openapi.foodsafetykorea.go.kr/api/{$encodedKey}/I2570/json/1/5/BRCD_NO={$encodedCode}";
        $i2570 = httpFetchJson($i2570Url, array(), 5);
        if ($i2570['ok'] && isset($i2570['data']['I2570']['row']) && is_array($i2570['data']['I2570']['row'])) {
            $rows = $i2570['data']['I2570']['row'];
            if (count($rows) > 0) {
                $chosen = $rows[0];
                foreach ($rows as $r) {
                    if (isset($r['PRDT_NM']) && cleanText($r['PRDT_NM']) !== '') {
                        $chosen = $r;
                        break;
                    }
                }
                $name = isset($chosen['PRDT_NM']) ? cleanText($chosen['PRDT_NM']) : '';
                if ($name !== '') {
                    return array(
                        'found' => true,
                        'name' => $name,
                        'brand' => isset($chosen['CMPNY_NM']) ? cleanText($chosen['CMPNY_NM']) : '',
                        'category' => isset($chosen['PRDLST_DCNM']) ? cleanText($chosen['PRDLST_DCNM']) : '',
                        'source' => '식약처(I2570)',
                    );
                }
            }
        }
    }

    return array(
        'found' => false,
        'apiWarning' => $apiWarning,
        'networkFailed' => $networkFailed,
    );
}

function lookupOpenFoodFacts($code) {
    $url = 'https://world.openfoodfacts.org/api/v2/product/' . rawurlencode($code) . '.json?fields=product_name_ko,product_name,brands,quantity';
    $res = httpFetchJson($url, array('User-Agent: CoupangBarcodeGenerator/' . APP_VERSION . ' (http://dogd485.dothome.co.kr)'), 4);
    if (!empty($res['networkError'])) {
        return array('found' => false, 'networkFailed' => true);
    }
    if (!$res['ok'] || !isset($res['data']['status']) || (int)$res['data']['status'] !== 1 || !isset($res['data']['product']) || !is_array($res['data']['product'])) {
        return array('found' => false, 'networkFailed' => false);
    }
    $p = $res['data']['product'];
    $name = isset($p['product_name_ko']) ? cleanText($p['product_name_ko']) : '';
    if ($name === '' && isset($p['product_name'])) {
        $name = cleanText($p['product_name']);
    }
    if ($name === '') return array('found' => false, 'networkFailed' => false);

    $qty = isset($p['quantity']) ? cleanText($p['quantity']) : '';
    if ($qty !== '' && stripos($name, $qty) === false) {
        $name .= ' ' . $qty;
    }
    return array(
        'found' => true,
        'name' => $name,
        'brand' => isset($p['brands']) ? cleanText($p['brands']) : '',
        'category' => '',
        'source' => 'OpenFoodFacts',
    );
}

/* -------------------------------------------------------------------------
 * Lightweight File Cache for External Lookups
 * ------------------------------------------------------------------------- */
function getCachedLookup($cacheKey) {
    $cache = readGuardedJsonFile(CACHE_FILE, array());
    if (!isset($cache[$cacheKey]) || !is_array($cache[$cacheKey])) return null;
    $entry = $cache[$cacheKey];
    if (!isset($entry['exp']) || time() > (int)$entry['exp']) return null;
    return isset($entry['payload']) && is_array($entry['payload']) ? $entry['payload'] : null;
}

function setCachedLookup($cacheKey, $payload, $ttlSec) {
    if (!isStorageWritable()) return;
    $cache = readGuardedJsonFile(CACHE_FILE, array());
    $now = time();
    // Prune expired and cap at 500 entries
    foreach ($cache as $k => $v) {
        if (!is_array($v) || !isset($v['exp']) || $now > (int)$v['exp']) {
            unset($cache[$k]);
        }
    }
    if (count($cache) >= 500) {
        $cache = array_slice($cache, -400, null, true);
    }
    $cache[$cacheKey] = array(
        'exp' => $now + $ttlSec,
        'payload' => $payload,
    );
    writeGuardedJsonFile(CACHE_FILE, $cache);
}

/* -------------------------------------------------------------------------
 * Route Handlers
 * ------------------------------------------------------------------------- */
function handleStatus($cfg) {
    $foodApiConfigured = ($cfg['FOOD_API_KEY'] !== '');
    $adminConfigured = ($cfg['ADMIN_PASSWORD'] !== '');
    $writable = isStorageWritable();
    $dictExists = is_file(DICT_FILE) && is_readable(DICT_FILE);
    $isAdmin = verifyAdminRequest($cfg);

    sendJson(array(
        'ok' => true,
        'version' => APP_VERSION,
        'backend' => 'dothome-php',
        'foodApiConfigured' => $foodApiConfigured,
        'openFoodFacts' => true,
        'adminConfigured' => $adminConfigured,
        'kvConfigured' => ($writable || $dictExists),
        'storageWritable' => $writable,
        'isAdmin' => $isAdmin,
    ), 200, array('Cache-Control: no-store'));
}

function handleAdminLogin($cfg) {
    $secret = $cfg['ADMIN_PASSWORD'];
    if ($secret === '') {
        sendJson(array(
            'ok' => false,
            'error' => '닷홈 서버의 config.php 파일에 ADMIN_PASSWORD가 아직 설정되지 않았습니다.',
        ), 503, array('Cache-Control: no-store'));
    }
    $body = readJsonBody();
    if ($body === null) {
        sendJson(array('ok' => false, 'error' => '잘못된 요청 형식입니다.'), 400);
    }
    $password = isset($body['password']) && is_string($body['password']) ? trim($body['password']) : '';
    if ($password === '' || !hash_equals($secret, $password)) {
        sendJson(array('ok' => false, 'error' => '관리자 비밀번호가 일치하지 않습니다.'), 401, array('Cache-Control: no-store'));
    }

    $token = createAdminToken($secret);
    sendJson(
        array('ok' => true, 'isAdmin' => true),
        200,
        array(
            'Cache-Control: no-store',
            buildAdminCookieHeader($token, isHttpsRequest(), ADMIN_SESSION_TTL_SEC),
        )
    );
}

function handleAdminLogout() {
    sendJson(
        array('ok' => true, 'isAdmin' => false),
        200,
        array(
            'Cache-Control: no-store',
            buildAdminCookieHeader('', isHttpsRequest(), 0),
        )
    );
}

function handleGetDict() {
    $dict = readSharedDict();
    $writable = isStorageWritable();
    sendJson(array(
        'ok' => true,
        'kvConfigured' => ($writable || is_file(DICT_FILE)),
        'storageWritable' => $writable,
        'version' => $dict['version'],
        'count' => count($dict['items']),
        'items' => dictItemsForJson($dict['items']),
    ), 200, array('Cache-Control: no-store'));
}

function handleDeleteDictByCode($cfg, $code) {
    if (!verifyAdminRequest($cfg)) {
        sendJson(array('ok' => false, 'error' => '관리자 로그인이 필요합니다.'), 401, array('Cache-Control: no-store'));
    }
    if (!isStorageWritable()) {
        sendJson(array('ok' => false, 'error' => '닷홈 서버 data 폴더 쓰기 권한(707 또는 755)이 필요합니다.'), 503, array('Cache-Control: no-store'));
    }
    $code = normalizeCode($code);
    if ($code === '') {
        sendJson(array('ok' => false, 'error' => '삭제할 바코드 번호가 필요합니다.'), 400);
    }
    $current = readSharedDict();
    $nextItems = $current['items'];
    $existed = isset($nextItems[$code]);
    if ($existed) {
        unset($nextItems[$code]);
    }
    $saved = writeSharedDict($nextItems);
    if ($saved === null) {
        sendJson(array('ok' => false, 'error' => '서버 파일 저장에 실패했습니다. data 폴더 권한을 확인해 주세요.'), 500);
    }
    sendJson(array(
        'ok' => true,
        'deleted' => $existed,
        'version' => $saved['version'],
        'count' => count($saved['items']),
        'items' => dictItemsForJson($saved['items']),
    ), 200, array('Cache-Control: no-store'));
}

function handleUpsertDict($cfg) {
    if (!verifyAdminRequest($cfg)) {
        sendJson(array('ok' => false, 'error' => '관리자 로그인이 필요합니다.'), 401, array('Cache-Control: no-store'));
    }
    if (!isStorageWritable()) {
        sendJson(array('ok' => false, 'error' => '닷홈 서버 data 폴더 쓰기 권한(707 또는 755)이 필요합니다.'), 503, array('Cache-Control: no-store'));
    }
    $body = readJsonBody();
    if ($body === null) {
        sendJson(array('ok' => false, 'error' => '잘못된 JSON 요청입니다.'), 400);
    }

    if (isset($body['deleteCode']) && is_string($body['deleteCode'])) {
        handleDeleteDictByCode($cfg, $body['deleteCode']);
    }

    $current = readSharedDict();
    $nextItems = $current['items'];
    $now = (int)round(microtime(true) * 1000);
    $changed = 0;

    if (isset($body['clearAll']) && $body['clearAll'] === true) {
        $prevCount = count($current['items']);
        $saved = writeSharedDict(array());
        if ($saved === null) {
            sendJson(array('ok' => false, 'error' => '서버 파일 저장에 실패했습니다.'), 500);
        }
        sendJson(array(
            'ok' => true,
            'changed' => $prevCount,
            'version' => $saved['version'],
            'count' => 0,
            'items' => new stdClass(),
        ), 200, array('Cache-Control: no-store'));
    }

    if (isset($body['replaceAll']) && $body['replaceAll'] === true) {
        $nextItems = array();
    }

    if (isset($body['entries']) && is_array($body['entries'])) {
        $slice = array_slice($body['entries'], 0, 2000);
        foreach ($slice as $row) {
            if (!is_array($row)) continue;
            $code = normalizeCode(isset($row['code']) ? $row['code'] : '');
            $name = utf8Slice(cleanText(isset($row['name']) ? $row['name'] : ''), 120);
            if ($code === '' || strlen($code) > 64 || $name === '') continue;
            $nextItems[$code] = array(
                'name' => $name,
                'source' => '관리자 등록',
                'updatedAt' => $now,
            );
            $changed++;
        }
    } else {
        $code = normalizeCode(isset($body['code']) ? $body['code'] : '');
        $name = utf8Slice(cleanText(isset($body['name']) ? $body['name'] : ''), 120);
        $prevCode = normalizeCode(isset($body['prevCode']) ? $body['prevCode'] : '');
        if ($code === '' || strlen($code) > 64 || $name === '') {
            sendJson(array('ok' => false, 'error' => '바코드 번호와 상품명을 모두 입력해 주세요.'), 400);
        }
        if ($prevCode !== '' && $prevCode !== $code && isset($nextItems[$prevCode])) {
            unset($nextItems[$prevCode]);
        }
        $nextItems[$code] = array(
            'name' => $name,
            'source' => '관리자 등록',
            'updatedAt' => $now,
        );
        $changed = 1;
    }

    if ($changed === 0 && !(isset($body['replaceAll']) && $body['replaceAll'] === true)) {
        sendJson(array('ok' => false, 'error' => '저장할 유효한 바코드·상품명이 없습니다.'), 400);
    }

    $saved = writeSharedDict($nextItems);
    if ($saved === null) {
        sendJson(array('ok' => false, 'error' => '서버 파일 저장에 실패했습니다. data 폴더 권한을 확인해 주세요.'), 500);
    }
    sendJson(array(
        'ok' => true,
        'changed' => $changed,
        'version' => $saved['version'],
        'count' => count($saved['items']),
        'items' => dictItemsForJson($saved['items']),
    ), 200, array('Cache-Control: no-store'));
}

function handleLookup($cfg) {
    $rawCode = normalizeCode(isset($_GET['code']) ? $_GET['code'] : '');
    $code = preg_replace('/[\s-]+/', '', $rawCode);
    $apiKey = $cfg['FOOD_API_KEY'];
    $foodApiConfigured = ($apiKey !== '');

    // 1) Shared Admin Dictionary FIRST (always fresh, overrides external DB)
    if ($rawCode !== '') {
        $shared = readSharedDict();
        $hit = lookupInSharedDict($shared['items'], $rawCode);
        if ($hit !== null) {
            sendJson(array(
                'ok' => true,
                'found' => true,
                'code' => $hit['code'],
                'name' => $hit['entry']['name'],
                'brand' => '',
                'category' => '',
                'source' => '관리자 등록',
                'locked' => true,
                'foodApiConfigured' => $foodApiConfigured,
            ), 200, array('Cache-Control: no-store'));
        }
    }

    // 2) External DB lookup only supports 8~18 digit product barcodes
    if (!preg_match('/^\d{8,18}$/', $code)) {
        sendJson(array(
            'ok' => true,
            'found' => false,
            'code' => $rawCode,
            'reason' => '등록된 상품명이 없습니다. (미등록 바코드 수동 등록은 관리자만 가능)',
            'foodApiConfigured' => $foodApiConfigured,
        ), 200, array('Cache-Control: no-store'));
    }

    // 3) File cache check
    $cacheKey = $code . '_' . ($foodApiConfigured ? '1' : '0');
    $cached = getCachedLookup($cacheKey);
    if ($cached !== null) {
        sendJson($cached, 200, array('Cache-Control: no-store'));
    }

    $result = null;
    $apiWarning = null;
    $outboundBlocked = false;

    if ($foodApiConfigured) {
        $mfds = lookupFoodSafetyKorea($code, $apiKey);
        if (!empty($mfds['found'])) {
            $result = $mfds;
        } else {
            if (!empty($mfds['apiWarning'])) $apiWarning = $mfds['apiWarning'];
            if (!empty($mfds['networkFailed'])) $outboundBlocked = true;
        }
    }

    if ($result === null) {
        $off = lookupOpenFoodFacts($code);
        if (!empty($off['found'])) {
            $result = $off;
        } elseif (!empty($off['networkFailed'])) {
            $outboundBlocked = true;
        }
    }

    if ($result !== null) {
        $payload = array(
            'ok' => true,
            'found' => true,
            'code' => $code,
            'name' => $result['name'],
            'brand' => isset($result['brand']) ? $result['brand'] : '',
            'category' => isset($result['category']) ? $result['category'] : '',
            'source' => $result['source'],
            'locked' => true,
            'foodApiConfigured' => $foodApiConfigured,
        );
        setCachedLookup($cacheKey, $payload, 86400);
    } else {
        $payload = array(
            'ok' => true,
            'found' => false,
            'code' => $code,
            'foodApiConfigured' => $foodApiConfigured,
        );
        if ($apiWarning !== null) {
            $payload['warning'] = $apiWarning;
        }
        if ($outboundBlocked) {
            $payload['outboundBlocked'] = true;
            $payload['warning'] = '닷홈 서버 외부 API 방화벽이 막혀 있을 수 있습니다. (닷홈 1:1 문의로 외부 API 방화벽 해제 요청 가능)';
        }
        // Only cache non-network-failure misses
        if (!$outboundBlocked) {
            setCachedLookup($cacheKey, $payload, 300);
        }
    }

    sendJson($payload, 200, array('Cache-Control: no-store'));
}

/* -------------------------------------------------------------------------
 * Router Entry Point
 * ------------------------------------------------------------------------- */
$cfg = loadAppConfig();
$method = isset($_SERVER['REQUEST_METHOD']) ? strtoupper($_SERVER['REQUEST_METHOD']) : 'GET';

$route = isset($_GET['route']) ? trim((string)$_GET['route'], '/') : '';
if ($route === '' && isset($_SERVER['PATH_INFO'])) {
    $route = trim((string)$_SERVER['PATH_INFO'], '/');
}
if ($route === '' && isset($_SERVER['REQUEST_URI'])) {
    $uriPath = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
    if (is_string($uriPath) && preg_match('#^/api/(.+)$#', $uriPath, $m)) {
        $route = trim($m[1], '/');
    }
}

if ($route === 'status') {
    if ($method !== 'GET') sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
    handleStatus($cfg);
}

if ($route === 'admin/login') {
    if ($method !== 'POST') sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
    handleAdminLogin($cfg);
}

if ($route === 'admin/logout') {
    if ($method !== 'POST') sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
    handleAdminLogout();
}

if ($route === 'dict') {
    if ($method === 'GET') handleGetDict();
    if ($method === 'POST') handleUpsertDict($cfg);
    if ($method === 'DELETE') {
        $code = isset($_GET['code']) ? $_GET['code'] : '';
        handleDeleteDictByCode($cfg, $code);
    }
    sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
}

if ($route === 'dict/delete') {
    if ($method !== 'POST') sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
    $body = readJsonBody();
    $code = is_array($body) && isset($body['code']) ? $body['code'] : (isset($_GET['code']) ? $_GET['code'] : '');
    handleDeleteDictByCode($cfg, $code);
}

if ($route === 'lookup') {
    if ($method !== 'GET') sendJson(array('ok' => false, 'error' => 'Method Not Allowed'), 405);
    handleLookup($cfg);
}

sendJson(array('ok' => false, 'error' => 'Not Found'), 404);
