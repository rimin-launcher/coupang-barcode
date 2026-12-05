/**
 * Cloudflare Worker API for coupang-barcode.link (v3.5)
 * - Static site assets in ./public are served directly from Cloudflare CDN.
 * - /api/* routes are handled here via run_worker_first: ["/api/*"].
 *
 * Environment secrets (Cloudflare Dashboard -> Settings -> Variables and Secrets):
 *   FOOD_API_KEY   : 식품안전나라 OpenAPI 무료 인증키 (C005 / I2570)
 *   ADMIN_PASSWORD : 관리자 전용 비밀번호 (미등록 바코드 수동 등록·수정·삭제 권한)
 *
 * KV Binding (auto-provisioned via wrangler.jsonc):
 *   PRODUCT_DICT   : 관리자 공용 상품 사전 저장소 (모든 사용자에게 자동 반영)
 */

const APP_VERSION = '3.5';
const DICT_KV_KEY = 'custom_dict_v1';
const ADMIN_COOKIE_NAME = 'dj1_admin_session';
const ADMIN_SESSION_TTL_SEC = 60 * 60 * 24 * 7; // 7 days

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'X-Content-Type-Options': 'nosniff',
};

function jsonResponse(body, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...JSON_HEADERS, ...extraHeaders },
  });
}

function cleanText(val) {
  return typeof val === 'string' ? val.replace(/\s+/g, ' ').trim() : '';
}

function normalizeCode(raw) {
  return typeof raw === 'string' ? raw.trim() : '';
}

/* -------------------------------------------------------------------------
 * Web Crypto HMAC-SHA256 Admin Session Auth
 * ------------------------------------------------------------------------- */
function timingSafeEqualBytes(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a[i] ^ b[i];
  }
  return diff === 0;
}

function timingSafeEqualStr(a, b) {
  const enc = new TextEncoder();
  const ba = enc.encode(String(a || ''));
  const bb = enc.encode(String(b || ''));
  if (ba.length !== bb.length) {
    // Still run constant-time loop on dummy length to avoid early return leakage
    let dummy = 1;
    for (let i = 0; i < ba.length; i++) dummy |= ba[i] ^ (bb[i % (bb.length || 1)] || 0);
    return dummy === 0 && false;
  }
  return timingSafeEqualBytes(ba, bb);
}

function toBase64Url(bytes) {
  let binary = '';
  for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function fromBase64Url(str) {
  const padded = str.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((str.length + 3) % 4);
  const binary = atob(padded);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}

async function hmacSign(secret, data) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(`dj1-admin-v1:${secret}`),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const sig = await crypto.subtle.sign('HMAC', key, enc.encode(data));
  return new Uint8Array(sig);
}

async function createAdminToken(secret) {
  const payloadObj = {
    role: 'admin',
    exp: Date.now() + ADMIN_SESSION_TTL_SEC * 1000,
  };
  const payload = toBase64Url(new TextEncoder().encode(JSON.stringify(payloadObj)));
  const sig = toBase64Url(await hmacSign(secret, payload));
  return `${payload}.${sig}`;
}

function parseCookies(request) {
  const header = request.headers.get('Cookie') || '';
  const map = {};
  header.split(';').forEach((part) => {
    const idx = part.indexOf('=');
    if (idx === -1) return;
    const k = part.slice(0, idx).trim();
    const v = part.slice(idx + 1).trim();
    if (k) map[k] = v;
  });
  return map;
}

function getAdminSecret(env) {
  return typeof env.ADMIN_PASSWORD === 'string' ? env.ADMIN_PASSWORD.trim() : '';
}

async function verifyAdminRequest(request, env) {
  const secret = getAdminSecret(env);
  if (!secret) return false;
  const cookies = parseCookies(request);
  const token = cookies[ADMIN_COOKIE_NAME];
  if (!token || !token.includes('.')) return false;
  const parts = token.split('.');
  if (parts.length !== 2) return false;
  const [payload, sigB64] = parts;
  if (!payload || !sigB64) return false;

  try {
    const expectedSig = await hmacSign(secret, payload);
    const actualSig = fromBase64Url(sigB64);
    if (!timingSafeEqualBytes(expectedSig, actualSig)) return false;

    const payloadJson = new TextDecoder().decode(fromBase64Url(payload));
    const parsed = JSON.parse(payloadJson);
    if (!parsed || parsed.role !== 'admin' || typeof parsed.exp !== 'number') return false;
    if (Date.now() > parsed.exp) return false;
    return true;
  } catch {
    return false;
  }
}

function buildAdminCookieHeader(token, isHttps, maxAgeSec) {
  const parts = [
    `${ADMIN_COOKIE_NAME}=${token}`,
    'Path=/api',
    'HttpOnly',
    'SameSite=Lax',
    `Max-Age=${maxAgeSec}`,
  ];
  if (isHttps) parts.push('Secure');
  return parts.join('; ');
}

/* -------------------------------------------------------------------------
 * Shared Custom Product Dictionary (Cloudflare KV)
 * ------------------------------------------------------------------------- */
function hasKv(env) {
  return Boolean(
    env &&
    env.PRODUCT_DICT &&
    typeof env.PRODUCT_DICT.get === 'function' &&
    typeof env.PRODUCT_DICT.put === 'function'
  );
}

async function readSharedDict(env) {
  if (!hasKv(env)) return { version: 0, items: {} };
  try {
    const raw = await env.PRODUCT_DICT.get(DICT_KV_KEY, 'json');
    if (raw && typeof raw === 'object' && raw.items && typeof raw.items === 'object') {
      return {
        version: typeof raw.version === 'number' ? raw.version : 0,
        items: raw.items,
      };
    }
  } catch {
    // Ignore corrupt/empty KV state
  }
  return { version: 0, items: {} };
}

async function writeSharedDict(env, items) {
  const payload = {
    version: Date.now(),
    items,
  };
  await env.PRODUCT_DICT.put(DICT_KV_KEY, JSON.stringify(payload));
  return payload;
}

function lookupInSharedDict(items, rawCode) {
  if (!items || typeof items !== 'object') return null;
  const key = normalizeCode(rawCode);
  if (!key) return null;
  if (items[key] && items[key].name) return { code: key, entry: items[key] };
  const digits = key.replace(/[\s-]/g, '');
  if (digits && items[digits] && items[digits].name) return { code: digits, entry: items[digits] };
  return null;
}

/* -------------------------------------------------------------------------
 * External Product Lookup (FoodSafetyKorea C005/I2570 + OpenFoodFacts)
 * ------------------------------------------------------------------------- */
async function fetchJsonWithTimeout(url, options = {}, timeoutMs = 5000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    if (!res.ok) return { ok: false, status: res.status, data: null };
    const data = await res.json();
    return { ok: true, status: res.status, data };
  } catch (err) {
    return { ok: false, error: err && err.name === 'AbortError' ? 'timeout' : 'network', data: null };
  } finally {
    clearTimeout(timer);
  }
}

async function lookupFoodSafetyKorea(code, apiKey) {
  const encodedKey = encodeURIComponent(apiKey);
  const encodedCode = encodeURIComponent(code);
  let apiWarning = null;

  // 1) C005: 식품의약품안전처 바코드연계제품정보
  const c005Url = `http://openapi.foodsafetykorea.go.kr/api/${encodedKey}/C005/json/1/5/BAR_CD=${encodedCode}`;
  const c005 = await fetchJsonWithTimeout(c005Url, { headers: { Accept: 'application/json' } }, 5000);
  if (c005.ok && c005.data && c005.data.C005) {
    const rows = c005.data.C005.row;
    if (Array.isArray(rows) && rows.length > 0) {
      const row = rows.find((r) => cleanText(r.PRDLST_NM)) || rows[0];
      const name = cleanText(row.PRDLST_NM);
      if (name) {
        return {
          found: true,
          name,
          brand: cleanText(row.BSSH_NM),
          category: cleanText(row.PRDLST_DCNM),
          source: '식약처(C005)',
        };
      }
    }
    const resCode = c005.data.C005.RESULT && c005.data.C005.RESULT.CODE;
    if (resCode && resCode !== 'INFO-000' && resCode !== 'INFO-200') {
      apiWarning = c005.data.C005.RESULT.MSG || resCode;
    }
  } else if (c005.ok && c005.data && c005.data.RESULT && c005.data.RESULT.CODE) {
    const resCode = c005.data.RESULT.CODE;
    if (resCode !== 'INFO-000' && resCode !== 'INFO-200') {
      apiWarning = c005.data.RESULT.MSG || resCode;
    }
  }

  // 2) I2570: 유통바코드 (보조 조회)
  const i2570Url = `http://openapi.foodsafetykorea.go.kr/api/${encodedKey}/I2570/json/1/5/BRCD_NO=${encodedCode}`;
  const i2570 = await fetchJsonWithTimeout(i2570Url, { headers: { Accept: 'application/json' } }, 5000);
  if (i2570.ok && i2570.data && i2570.data.I2570) {
    const rows = i2570.data.I2570.row;
    if (Array.isArray(rows) && rows.length > 0) {
      const row = rows.find((r) => cleanText(r.PRDT_NM)) || rows[0];
      const name = cleanText(row.PRDT_NM);
      if (name) {
        return {
          found: true,
          name,
          brand: cleanText(row.CMPNY_NM),
          category: cleanText(row.PRDLST_DCNM || ''),
          source: '식약처(I2570)',
        };
      }
    }
  }

  return { found: false, apiWarning };
}

async function lookupOpenFoodFacts(code) {
  const url = `https://world.openfoodfacts.org/api/v2/product/${encodeURIComponent(code)}.json?fields=product_name_ko,product_name,brands,quantity`;
  const res = await fetchJsonWithTimeout(
    url,
    {
      headers: {
        Accept: 'application/json',
        'User-Agent': `CoupangBarcodeGenerator/${APP_VERSION} (https://coupang-barcode.link)`,
      },
    },
    4500
  );
  if (!res.ok || !res.data || res.data.status !== 1 || !res.data.product) {
    return { found: false };
  }
  const p = res.data.product;
  let name = cleanText(p.product_name_ko) || cleanText(p.product_name);
  if (!name) return { found: false };

  const qty = cleanText(p.quantity);
  if (qty && !name.toLowerCase().includes(qty.toLowerCase())) {
    name = `${name} ${qty}`;
  }
  return {
    found: true,
    name,
    brand: cleanText(p.brands),
    category: '',
    source: 'OpenFoodFacts',
  };
}

/* -------------------------------------------------------------------------
 * Route Handlers
 * ------------------------------------------------------------------------- */
async function handleStatus(request, env) {
  const foodApiConfigured = Boolean(typeof env.FOOD_API_KEY === 'string' && env.FOOD_API_KEY.trim());
  const adminConfigured = Boolean(getAdminSecret(env));
  const kvConfigured = hasKv(env);
  const isAdmin = await verifyAdminRequest(request, env);
  return jsonResponse(
    {
      ok: true,
      version: APP_VERSION,
      foodApiConfigured,
      openFoodFacts: true,
      adminConfigured,
      kvConfigured,
      isAdmin,
    },
    200,
    { 'Cache-Control': 'no-store' }
  );
}

async function handleAdminLogin(request, env) {
  const secret = getAdminSecret(env);
  if (!secret) {
    return jsonResponse(
      { ok: false, error: 'Cloudflare에 ADMIN_PASSWORD 시크릿이 아직 설정되지 않았습니다.' },
      503,
      { 'Cache-Control': 'no-store' }
    );
  }
  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ ok: false, error: '잘못된 요청 형식입니다.' }, 400);
  }
  const password = typeof body.password === 'string' ? body.password.trim() : '';
  if (!password || !timingSafeEqualStr(password, secret)) {
    return jsonResponse({ ok: false, error: '관리자 비밀번호가 일치하지 않습니다.' }, 401, {
      'Cache-Control': 'no-store',
    });
  }

  const token = await createAdminToken(secret);
  const isHttps = new URL(request.url).protocol === 'https:';
  return jsonResponse(
    { ok: true, isAdmin: true },
    200,
    {
      'Cache-Control': 'no-store',
      'Set-Cookie': buildAdminCookieHeader(token, isHttps, ADMIN_SESSION_TTL_SEC),
    }
  );
}

async function handleAdminLogout(request) {
  const isHttps = new URL(request.url).protocol === 'https:';
  return jsonResponse(
    { ok: true, isAdmin: false },
    200,
    {
      'Cache-Control': 'no-store',
      'Set-Cookie': buildAdminCookieHeader('', isHttps, 0),
    }
  );
}

async function handleGetDict(env) {
  const kvConfigured = hasKv(env);
  const dict = await readSharedDict(env);
  return jsonResponse(
    {
      ok: true,
      kvConfigured,
      version: dict.version,
      count: Object.keys(dict.items).length,
      items: dict.items,
    },
    200,
    { 'Cache-Control': 'no-store' }
  );
}

async function handleUpsertDict(request, env) {
  if (!(await verifyAdminRequest(request, env))) {
    return jsonResponse({ ok: false, error: '관리자 로그인이 필요합니다.' }, 401, {
      'Cache-Control': 'no-store',
    });
  }
  if (!hasKv(env)) {
    return jsonResponse(
      { ok: false, error: '서버 공용 저장소(PRODUCT_DICT KV)가 연결되지 않았습니다.' },
      503,
      { 'Cache-Control': 'no-store' }
    );
  }

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ ok: false, error: '잘못된 JSON 요청입니다.' }, 400);
  }

  const current = await readSharedDict(env);
  let nextItems = { ...current.items };
  const now = Date.now();
  let changed = 0;

  if (body.clearAll === true) {
    nextItems = {};
    const saved = await writeSharedDict(env, nextItems);
    return jsonResponse(
      { ok: true, changed: Object.keys(current.items).length, version: saved.version, count: 0, items: saved.items },
      200,
      { 'Cache-Control': 'no-store' }
    );
  }

  if (body.replaceAll === true) {
    nextItems = {};
  }

  if (Array.isArray(body.entries)) {
    for (const row of body.entries.slice(0, 2000)) {
      const code = normalizeCode(row && row.code);
      const name = cleanText(row && row.name).slice(0, 120);
      if (!code || code.length > 64 || !name) continue;
      nextItems[code] = { name, source: '관리자 등록', updatedAt: now };
      changed++;
    }
  } else {
    const code = normalizeCode(body.code);
    const name = cleanText(body.name).slice(0, 120);
    const prevCode = normalizeCode(body.prevCode);
    if (!code || code.length > 64 || !name) {
      return jsonResponse({ ok: false, error: '바코드 번호와 상품명을 모두 입력해 주세요.' }, 400);
    }
    if (prevCode && prevCode !== code && nextItems[prevCode]) {
      delete nextItems[prevCode];
    }
    nextItems[code] = { name, source: '관리자 등록', updatedAt: now };
    changed = 1;
  }

  if (changed === 0 && !body.replaceAll) {
    return jsonResponse({ ok: false, error: '저장할 유효한 바코드·상품명이 없습니다.' }, 400);
  }

  const saved = await writeSharedDict(env, nextItems);
  return jsonResponse(
    {
      ok: true,
      changed,
      version: saved.version,
      count: Object.keys(saved.items).length,
      items: saved.items,
    },
    200,
    { 'Cache-Control': 'no-store' }
  );
}

async function handleDeleteDict(request, env) {
  if (!(await verifyAdminRequest(request, env))) {
    return jsonResponse({ ok: false, error: '관리자 로그인이 필요합니다.' }, 401, {
      'Cache-Control': 'no-store',
    });
  }
  if (!hasKv(env)) {
    return jsonResponse(
      { ok: false, error: '서버 공용 저장소(PRODUCT_DICT KV)가 연결되지 않았습니다.' },
      503,
      { 'Cache-Control': 'no-store' }
    );
  }
  const url = new URL(request.url);
  const code = normalizeCode(url.searchParams.get('code') || '');
  if (!code) {
    return jsonResponse({ ok: false, error: '삭제할 바코드 번호가 필요합니다.' }, 400);
  }

  const current = await readSharedDict(env);
  const nextItems = { ...current.items };
  const existed = Boolean(nextItems[code]);
  if (existed) delete nextItems[code];

  const saved = await writeSharedDict(env, nextItems);
  return jsonResponse(
    {
      ok: true,
      deleted: existed,
      version: saved.version,
      count: Object.keys(saved.items).length,
      items: saved.items,
    },
    200,
    { 'Cache-Control': 'no-store' }
  );
}

async function handleLookup(request, env, ctx) {
  const url = new URL(request.url);
  const rawCode = normalizeCode(url.searchParams.get('code') || '');
  const code = rawCode.replace(/[\s-]/g, '');
  const apiKey = typeof env.FOOD_API_KEY === 'string' ? env.FOOD_API_KEY.trim() : '';
  const foodApiConfigured = Boolean(apiKey);

  // 1) Check Admin-managed Shared Dictionary (KV) FIRST — always fresh, overrides external DB
  if (rawCode && hasKv(env)) {
    const shared = await readSharedDict(env);
    const hit = lookupInSharedDict(shared.items, rawCode);
    if (hit) {
      return jsonResponse(
        {
          ok: true,
          found: true,
          code: hit.code,
          name: hit.entry.name,
          brand: '',
          category: '',
          source: '관리자 등록',
          locked: true,
          foodApiConfigured,
        },
        200,
        { 'Cache-Control': 'no-store' }
      );
    }
  }

  // 2) External DB lookup only supports 8~18 digit product barcodes
  if (!/^\d{8,18}$/.test(code)) {
    return jsonResponse(
      {
        ok: true,
        found: false,
        code: rawCode,
        reason: '등록된 상품명이 없습니다. (미등록 바코드 수동 등록은 관리자만 가능)',
        foodApiConfigured,
      },
      200,
      { 'Cache-Control': 'no-store' }
    );
  }

  // 3) Check Cloudflare Edge Cache for external API responses
  const cacheKeyUrl = new URL(request.url);
  cacheKeyUrl.search = `?code=${code}&fk=${foodApiConfigured ? '1' : '0'}&v=35`;
  const cacheKey = new Request(cacheKeyUrl.toString(), { method: 'GET' });
  try {
    const cached = await caches.default.match(cacheKey);
    if (cached) return cached;
  } catch {
    // Cache API unavailable in local unit tests
  }

  let result = null;
  let apiWarning = null;

  if (foodApiConfigured) {
    const mfds = await lookupFoodSafetyKorea(code, apiKey);
    if (mfds.found) {
      result = mfds;
    } else if (mfds.apiWarning) {
      apiWarning = mfds.apiWarning;
    }
  }

  if (!result) {
    const off = await lookupOpenFoodFacts(code);
    if (off.found) result = off;
  }

  const payload = result
    ? {
        ok: true,
        found: true,
        code,
        name: result.name,
        brand: result.brand || '',
        category: result.category || '',
        source: result.source,
        locked: true,
        foodApiConfigured,
      }
    : {
        ok: true,
        found: false,
        code,
        foodApiConfigured,
        ...(apiWarning ? { warning: apiWarning } : {}),
      };

  const cacheTtl = result ? 86400 : 300;
  const response = jsonResponse(payload, 200, {
    'Cache-Control': `public, max-age=${cacheTtl}`,
  });

  try {
    if (ctx && typeof ctx.waitUntil === 'function') {
      ctx.waitUntil(caches.default.put(cacheKey, response.clone()));
    }
  } catch {
    // Ignore cache write errors
  }

  return response;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (url.pathname === '/api/status') {
      if (request.method !== 'GET') return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      return handleStatus(request, env);
    }

    if (url.pathname === '/api/admin/login') {
      if (request.method !== 'POST') return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      return handleAdminLogin(request, env);
    }

    if (url.pathname === '/api/admin/logout') {
      if (request.method !== 'POST') return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      return handleAdminLogout(request);
    }

    if (url.pathname === '/api/dict') {
      if (request.method === 'GET') return handleGetDict(env);
      if (request.method === 'POST') return handleUpsertDict(request, env);
      if (request.method === 'DELETE') return handleDeleteDict(request, env);
      return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
    }

    if (url.pathname === '/api/dict/delete') {
      if (request.method !== 'POST') return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      let body = null;
      try { body = await request.json(); } catch {}
      const code = body && typeof body.code === 'string' ? body.code : (url.searchParams.get('code') || '');
      const delUrl = new URL(request.url);
      delUrl.searchParams.set('code', code);
      const delReq = new Request(delUrl.toString(), { method: 'DELETE', headers: request.headers });
      return handleDeleteDict(delReq, env);
    }

    if (url.pathname === '/api/lookup') {
      if (request.method !== 'GET') return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      return handleLookup(request, env, ctx);
    }

    if (url.pathname.startsWith('/api/')) {
      return jsonResponse({ ok: false, error: 'Not Found' }, 404);
    }

    if (env.ASSETS && typeof env.ASSETS.fetch === 'function') {
      return env.ASSETS.fetch(request);
    }
    return new Response('Not Found', { status: 404 });
  },
};
