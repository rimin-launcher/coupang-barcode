/**
 * Cloudflare Worker API for coupang-barcode.link
 * - Static site assets in ./public are served directly from Cloudflare CDN.
 * - /api/* routes are handled here via run_worker_first: ["/api/*"].
 *
 * Environment secret (optional, set in Cloudflare Dashboard -> Settings -> Variables and Secrets):
 *   FOOD_API_KEY : 식품안전나라 OpenAPI 무료 인증키 (C005 바코드연계제품정보 / I2570 유통바코드)
 */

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

function cleanText(val) {
  return typeof val === 'string' ? val.replace(/\s+/g, ' ').trim() : '';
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
      const row = rows.find(r => cleanText(r.PRDLST_NM)) || rows[0];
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
      const row = rows.find(r => cleanText(r.PRDT_NM)) || rows[0];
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
        'User-Agent': 'CoupangBarcodeGenerator/3.4 (https://coupang-barcode.link)',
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

async function handleLookup(request, env, ctx) {
  const url = new URL(request.url);
  const rawCode = (url.searchParams.get('code') || '').trim();
  const code = rawCode.replace(/[\s-]/g, '');
  const apiKey = typeof env.FOOD_API_KEY === 'string' ? env.FOOD_API_KEY.trim() : '';
  const foodApiConfigured = Boolean(apiKey);

  if (!/^\d{8,18}$/.test(code)) {
    return jsonResponse(
      {
        ok: true,
        found: false,
        code: rawCode,
        reason: '상품 바코드(8~18자리 숫자)만 자동 조회할 수 있습니다.',
        foodApiConfigured,
      },
      200,
      { 'Cache-Control': 'no-store' }
    );
  }

  // Check Cloudflare Edge Cache first (key includes whether FOOD_API_KEY is active)
  const cacheKeyUrl = new URL(request.url);
  cacheKeyUrl.search = `?code=${code}&fk=${foodApiConfigured ? '1' : '0'}`;
  const cacheKey = new Request(cacheKeyUrl.toString(), { method: 'GET' });
  try {
    const cached = await caches.default.match(cacheKey);
    if (cached) return cached;
  } catch {
    // Cache API unavailable in local unit test environments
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
      if (request.method !== 'GET') {
        return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      }
      const foodApiConfigured = Boolean(
        typeof env.FOOD_API_KEY === 'string' && env.FOOD_API_KEY.trim()
      );
      return jsonResponse(
        {
          ok: true,
          foodApiConfigured,
          openFoodFacts: true,
        },
        200,
        { 'Cache-Control': 'no-store' }
      );
    }

    if (url.pathname === '/api/lookup') {
      if (request.method !== 'GET') {
        return jsonResponse({ ok: false, error: 'Method Not Allowed' }, 405);
      }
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
