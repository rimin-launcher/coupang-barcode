#!/usr/bin/env python3
"""
Build the 100% offline standalone single-file HTML edition of 대전1 바코드 생성기.

Reads:
  - public/index.html (kept completely untouched)
  - dothome-site/data/product_dict.php (or live https://coupang-barcode.link/api/dict with --fetch-live)

Generates:
  - offline/대전1_바코드생성기_오프라인.html
  - offline/barcode-generator-offline.html
  - barcode-generator-offline.zip (repo root, 1-click download)
  - Syncs offline HTML + zip to /home/antigravity/barcode-generator/ if present.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_HTML = ROOT / "public" / "index.html"
DICT_PHP = ROOT / "dothome-site" / "data" / "product_dict.php"
OFFLINE_DIR = ROOT / "offline"
KO_HTML = OFFLINE_DIR / "대전1_바코드생성기_오프라인.html"
ASCII_HTML = OFFLINE_DIR / "barcode-generator-offline.html"
OUT_ZIP = ROOT / "barcode-generator-offline.zip"
BACKUP_DIR = Path("/home/antigravity/barcode-generator")


def load_seeded_items(fetch_live: bool = False) -> dict[str, dict]:
    if fetch_live:
        proc = subprocess.run(
            ["curl", "-fsSL", "https://coupang-barcode.link/api/dict"],
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout)
        items = payload.get("items") or {}
    else:
        raw = DICT_PHP.read_text(encoding="utf-8")
        lines = raw.splitlines()
        if lines and lines[0].lstrip().startswith("<?php"):
            raw = "\n".join(lines[1:])
        payload = json.loads(raw)
        items = payload.get("items") or {}

    if not isinstance(items, dict) or len(items) == 0:
        raise RuntimeError("Loaded product dictionary is empty!")

    normalized: dict[str, dict] = {}
    for code, info in items.items():
        clean_code = str(code).strip()
        if isinstance(info, str):
            name = info.strip()
            updated_at = 0
        else:
            name = str((info or {}).get("name") or "").strip()
            updated_at = int((info or {}).get("updatedAt") or 0)
        if clean_code and name:
            normalized[clean_code] = {
                "name": name,
                "source": "오프라인 사전",
                "updatedAt": updated_at,
            }
    return normalized


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"[{label}] expected exactly 1 match, found {count}")
    return text.replace(old, new, 1)


def build_offline_html(src: str, items: dict[str, dict]) -> str:
    n_items = len(items)
    embedded_json = json.dumps(items, ensure_ascii=False, indent=8).replace("</", "<\\/")
    html = src

    # 1. Head metadata & title
    html = replace_once(
        html,
        '  <meta name="description" content="물류센터 현장 업무에 최적화된 바코드 생성기 & 토트 재고비우기 실패 기록장. 운송장 프린터 자동 인식 1장 인쇄, 단일·여러개(상품/토트 혼합) 생성, 고해상도 PNG 저장을 지원합니다." />\n'
        '  <title>대전1 바코드 생성기</title>\n'
        '  <link rel="canonical" href="https://coupang-barcode.link/" />\n',
        '  <meta name="description" content="인터넷 없이 PC·모바일에서 바로 열어 쓰는 100% 오프라인 단독 실행 대전1 바코드 생성기. 기본 상품 사전 내장, 단일·여러개·재고비우기 실패·파손 바코드 생성 및 1장 인쇄를 지원합니다." />\n'
        '  <title>대전1 바코드 생성기 (오프라인)</title>\n',
        "head-meta-title",
    )

    # 2. Offline badge style
    html = replace_once(
        html,
        """    .version-tag {
      font-family: var(--font-mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-3);
      background: var(--bg-muted);
      padding: 1px 6px;
      border-radius: 5px;
      flex-shrink: 0;
    }""",
        """    .version-tag {
      font-family: var(--font-mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-3);
      background: var(--bg-muted);
      padding: 1px 6px;
      border-radius: 5px;
      flex-shrink: 0;
    }

    .version-tag.offline-tag {
      color: var(--success);
      background: var(--success-bg);
      border: 1px solid var(--success-border);
    }

    #js-blocked-banner {
      max-width: 820px;
      margin: 12px auto 0;
      padding: 14px 16px;
      background: #fef2f2;
      border: 1.5px solid #fca5a5;
      border-radius: 12px;
      color: #7f1d1d;
      font-size: 13px;
      line-height: 1.55;
      word-break: keep-all;
      opacity: 0;
      animation: jsWarnReveal 0.01s linear 0.35s forwards;
    }

    #js-blocked-banner strong {
      color: #991b1b;
    }

    #js-blocked-banner ul {
      margin: 6px 0 0;
      padding-left: 18px;
    }

    #js-blocked-banner li {
      margin: 3px 0;
    }

    @keyframes jsWarnReveal {
      to { opacity: 1; }
    }""",
        "version-tag-css",
    )

    html = replace_once(
        html,
        "      #bookmark-prompt,\n",
        "      #bookmark-prompt,\n      #js-blocked-banner,\n",
        "hide-js-banner-in-print",
    )

    # 3. Header version tag, JS-blocked warning banner & dictionary button tooltip
    html = replace_once(
        html,
        '        <span class="version-tag">v3.7</span>',
        '        <span class="version-tag offline-tag">v3.7 오프라인</span>',
        "header-version-tag",
    )
    html = replace_once(
        html,
        '  </header>\n\n  <!-- ================= Main Studio Workspace ================= -->',
        '  </header>\n\n'
        '  <div id="js-blocked-banner" role="alert">\n'
        '    <strong>⚠️ 바코드가 안 뜨고 버튼이 안 눌리나요?</strong>\n'
        '    <div>현재 <strong>HTML 뷰어 / 파일 미리보기</strong> 등 자바스크립트(JS)가 차단된 화면으로 열려 있습니다.</div>\n'
        '    <ul>\n'
        '      <li><strong>안드로이드(갤럭시):</strong> <em>내 파일</em>에서 바로 누르면 <strong>HTML 뷰어</strong>로 열려 버튼이 동작하지 않습니다. 파일을 길게 눌러 <strong>연결 프로그램 → 삼성 인터넷 또는 Chrome</strong>으로 열어주세요.</li>\n'
        '      <li><strong>PC(윈도우):</strong> ZIP 압축을 <strong>먼저 모두 푼 뒤</strong>, 파일을 우클릭 → <strong>연결 프로그램 → Chrome 또는 Microsoft Edge</strong>로 열어주세요.</li>\n'
        '      <li><strong>아이폰(iOS):</strong> 기본 <em>파일</em> 앱 미리보기에서는 오프라인 HTML 스크립트 실행이 제한됩니다.</li>\n'
        '    </ul>\n'
        '    <div id="js-boot-error-detail" style="margin-top:6px;font-family:var(--font-mono);font-size:11.5px;"></div>\n'
        '  </div>\n\n'
        '  <!-- ================= Main Studio Workspace ================= -->',
        "insert-js-blocked-banner",
    )
    html = replace_once(
        html,
        '      <button type="button" class="btn" id="open-dict-btn" title="공용 상품 사전 조회 및 관리자 전용 수동 등록">',
        '      <button type="button" class="btn" id="open-dict-btn" title="오프라인 상품 사전 조회 및 상품 직접 등록">',
        "open-dict-btn-title",
    )

    # 4. Single mode buttons
    html = replace_once(
        html,
        '              <button type="button" class="chip accent hidden" id="single-admin-reg-btn" title="관리자 전용: 이 바코드 상품명 수동 등록/수정">+ 관리자 등록</button>\n'
        '              <button type="button" class="chip" id="single-lookup-btn" title="공용 상품 사전 및 식약처 API에서 상품명 자동 조회">상품명 조회</button>',
        '              <button type="button" class="chip accent hidden" id="single-admin-reg-btn" title="이 바코드의 상품명을 오프라인 사전에 등록/수정">+ 상품 등록</button>\n'
        '              <button type="button" class="chip" id="single-lookup-btn" title="오프라인 상품 사전에서 상품명 조회">사전 조회</button>',
        "single-mode-buttons",
    )

    # 5. Batch mode controls
    html = replace_once(
        html,
        '              <button type="button" class="btn btn-sm" id="batch-lookup-missing-btn" title="숫자 바코드의 상품명을 식약처·공용 사전에서 일괄 조회">상품명 일괄 조회</button>',
        '              <button type="button" class="btn btn-sm hidden" id="batch-lookup-missing-btn" title="오프라인 사전에서 상품명 일괄 적용">상품명 일괄 조회</button>',
        "batch-lookup-btn-hide",
    )
    html = replace_once(
        html,
        '            공용 상품 사전 · 자동 조회 상품명 바코드에 적용',
        '            오프라인 상품 사전 상품명 바코드에 자동 적용',
        "batch-use-dict-label",
    )

    # 6. Damage mode lookup button
    html = replace_once(
        html,
        '              <button type="button" class="chip" id="damage-lookup-btn" title="공용 상품 사전 및 식약처 API에서 상품명 자동 조회">상품명 조회</button>',
        '              <button type="button" class="chip" id="damage-lookup-btn" title="오프라인 상품 사전에서 상품명 조회">사전 조회</button>',
        "damage-lookup-btn",
    )

    # 7. Dictionary Drawer Markup (clean offline UI, no login box or online API guide)
    old_dict_drawer = """  <!-- ================= Product Dictionary Slide-Over Drawer ================= -->
  <div id="dict-backdrop" role="dialog" aria-modal="true" aria-labelledby="dict-title">
    <div id="dict-drawer">
      <div class="drawer-header">
        <h2 id="dict-title">상품 사전 · 관리자 전용 등록</h2>
        <button type="button" class="btn-ghost" id="close-dict-btn" aria-label="상품 사전 닫기" style="font-size: 18px; padding: 4px 9px;">&times;</button>
      </div>

      <div class="drawer-body">
        <div class="api-status-box">
          <div class="api-status-head">
            <strong style="color: var(--ink);">자동 상품명 조회 연동 상태</strong>
            <span class="api-badge partial" id="api-status-badge">확인 중...</span>
          </div>
          <div id="api-status-desc" style="font-size: 11.5px; line-height: 1.5; word-break: keep-all;">
            바코드 입력 시 <strong>① 공용 상품 사전 → ② 식약처 API → ③ OpenFoodFacts</strong> 순서로 상품명을 자동 조회해 바코드에 적용합니다.
          </div>
          <details class="api-guide-details" id="api-guide-details">
            <summary>식약처 무료 API 인증키 연결 방법 보기</summary>
            <div class="api-guide-body">
              <ol id="api-guide-list">
                <li><strong>식품안전나라 OpenAPI</strong>(foodsafetykorea.go.kr)에서 무료 인증키를 발급받습니다. (서비스: <code>C005</code> 바코드연계제품정보)</li>
                <li>닷홈 FTP의 <code>/html/config.php</code> 파일을 열어 <code>FOOD_API_KEY</code> 항목에 발급받은 인증키를 입력하고 저장합니다.</li>
                <li>새로고침하면 식약처 국내 식품 바코드 자동 조회가 즉시 활성화됩니다.</li>
              </ol>
            </div>
          </details>
        </div>

        <!-- Admin Authentication Box -->
        <div class="admin-auth-box" id="admin-auth-box">
          <div id="admin-login-view" style="display: flex; flex-direction: column; gap: 8px;">
            <div class="api-status-head">
              <strong style="color: var(--ink); font-size: 12.5px;">🔒 관리자 전용 수동 등록</strong>
              <span class="api-badge" id="admin-status-badge">잠김</span>
            </div>
            <div style="font-size: 11.5px; color: var(--ink-2); line-height: 1.45; word-break: keep-all;">
              인식되지 않는 바코드의 수동 등록·수정·삭제는 <strong>관리자만</strong> 가능합니다. 등록된 상품은 모든 사용자에게 자동 적용됩니다.
            </div>
            <form id="admin-login-form" class="admin-login-row">
              <input type="password" id="admin-password-input" class="input" placeholder="관리자 비밀번호 입력" autocomplete="current-password" style="flex: 1;" />
              <button type="submit" class="btn btn-sm btn-primary" id="admin-login-btn" style="white-space: nowrap;">관리자 로그인</button>
            </form>
            <details class="api-guide-details hidden" id="admin-setup-guide">
              <summary>관리자 비밀번호(ADMIN_PASSWORD) 설정 방법</summary>
              <div class="api-guide-body">
                <ol id="admin-setup-guide-list">
                  <li>닷홈 FTP의 <code>/html/config.php</code> 파일을 메모장 등으로 엽니다.</li>
                  <li><code>ADMIN_PASSWORD</code> 항목에 원하는 관리자 비밀번호를 입력하고 저장·업로드하면 즉시 활성화됩니다.</li>
                </ol>
              </div>
            </details>
          </div>

          <div id="admin-active-view" class="hidden" style="display: flex; align-items: center; justify-content: space-between; gap: 8px;">
            <div style="display: flex; flex-direction: column; gap: 2px;">
              <strong style="color: var(--success); font-size: 12.5px;">🔓 관리자 모드 로그인됨</strong>
              <span style="font-size: 11.5px; color: var(--ink-2);">수동 등록·수정·삭제한 상품은 모든 사용자에게 자동 반영됩니다.</span>
            </div>
            <button type="button" class="btn btn-sm" id="admin-logout-btn" style="white-space: nowrap;">로그아웃</button>
          </div>
        </div>

        <!-- Admin-only 1-Click Legacy LocalStorage Migration Banner -->
        <div class="photo-admin-box hidden" id="dict-legacy-migrate-box">
          <div style="display: flex; align-items: center; justify-content: space-between; gap: 8px;">
            <strong style="color: #1e40af; font-size: 12.5px;">📦 이전 버전 저장 상품 <span id="dict-legacy-count">0</span>개 발견</strong>
            <button type="button" class="btn-ghost btn-sm" id="dict-legacy-dismiss-btn" style="font-size: 11px; padding: 2px 6px;">숨기기</button>
          </div>
          <div style="font-size: 11.5px; color: var(--ink-2); line-height: 1.45; word-break: keep-all;">
            이전 버전(v3.4)에서 이 기기에 저장해 둔 상품명이 남아 있습니다. 아래 버튼을 누르면 공용 서버 사전으로 한 번에 옮겨집니다.
          </div>
          <button type="button" class="btn btn-sm btn-primary" id="dict-legacy-migrate-btn">공용 사전(서버)으로 한 번에 옮기기</button>
        </div>

        <!-- Admin-only Manual Registration Form -->
        <div class="rule-form-box hidden" id="dict-admin-form-box">
          <div class="section-head">
            <h3 class="section-title" id="dict-form-heading">미등록 상품 수동 등록 / 수정 (관리자)</h3>
            <div class="chip-row">
              <button type="button" class="chip accent" id="dict-open-photo-btn">사진으로 인식</button>
              <button type="button" class="btn-ghost btn-sm hidden" id="dict-cancel-edit-btn">취소</button>
            </div>
          </div>

          <div class="field">
            <div class="field-label-row">
              <label for="dict-code-input">상품 바코드 번호</label>
              <button type="button" class="chip" id="dict-lookup-btn">API 자동 조회</button>
            </div>
            <input type="text" id="dict-code-input" class="input mono" placeholder="예: 8809143483218" spellcheck="false" autocomplete="off" />
          </div>

          <div class="field">
            <label for="dict-name-input">상품명 (모든 사용자 바코드에 자동 표시 · 수정 불가)</label>
            <input type="text" id="dict-name-input" class="input" placeholder="예: 오늘차림 한돈 양념 불고기 600g" autocomplete="off" />
          </div>

          <button type="button" class="btn btn-primary" id="dict-save-btn">공용 상품 사전에 저장</button>
        </div>

        <!-- Admin-only Bulk Import -->
        <details class="panel-details hidden" id="dict-admin-bulk-box">
          <summary>
            <span>엑셀 · CSV 여러 개 한 번에 등록 (관리자)</span>
            <svg class="chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </summary>
          <div class="details-body" style="margin-top: 8px; gap: 8px;">
            <textarea id="dict-bulk-input" class="textarea compact mono" placeholder="엑셀(바코드 / 상품명 2열) 복사·붙여넣기 또는 쉼표(,)로 입력&#10;예:&#10;8809143483218, 오늘차림 한돈 양념 불고기 600g&#10;8801056070809, 생수 2L 6입"></textarea>
            <button type="button" class="btn btn-sm btn-primary" id="dict-bulk-save-btn">공용 사전에 일괄 저장</button>
          </div>
        </details>

        <!-- Shared Product List (Read-only for regular users; Edit/Delete unlocked for Admin) -->
        <div class="field" style="gap: 8px;">
          <div class="field-label-row">
            <label style="font-size: 13px; color: var(--ink);">등록된 공용 상품 (<span id="dict-list-count">0</span>개)</label>
            <input type="text" id="dict-search-input" class="input" placeholder="바코드·상품명 검색..." style="width: 170px; padding: 5px 9px; font-size: 12px;" />
          </div>
          <div class="dict-list" id="dict-list"></div>
        </div>
      </div>

      <div class="drawer-footer hidden" id="dict-admin-footer">
        <div style="display: flex; gap: 6px; flex-wrap: wrap;">
          <button type="button" class="btn btn-sm" id="dict-export-csv-btn">CSV 내보내기</button>
          <button type="button" class="btn btn-sm" id="dict-export-json-btn">JSON 백업</button>
          <label class="btn btn-sm" for="dict-import-input" style="cursor: pointer;">불러오기</label>
          <input type="file" id="dict-import-input" accept=".json,.csv,.tsv,.txt" class="hidden" />
        </div>
        <button type="button" class="btn btn-sm btn-danger-soft" id="dict-clear-all-btn">전체 비우기</button>
      </div>
    </div>
  </div>"""

    new_dict_drawer = f"""  <!-- ================= Offline Product Dictionary Slide-Over Drawer ================= -->
  <div id="dict-backdrop" role="dialog" aria-modal="true" aria-labelledby="dict-title">
    <div id="dict-drawer">
      <div class="drawer-header">
        <h2 id="dict-title">오프라인 상품 사전 (내 기기 저장)</h2>
        <button type="button" class="btn-ghost" id="close-dict-btn" aria-label="상품 사전 닫기" style="font-size: 18px; padding: 4px 9px;">&times;</button>
      </div>

      <div class="drawer-body">
        <div class="api-status-box">
          <div class="api-status-head">
            <strong style="color: var(--ink);">오프라인 단독 실행 모드</strong>
            <span class="api-badge connected" id="api-status-badge">오프라인 100% 동작</span>
          </div>
          <div id="api-status-desc" style="font-size: 11.5px; line-height: 1.5; word-break: keep-all;">
            인터넷 연결 없이 이 기기에서 바로 동작합니다. <strong>기본 {n_items}개 상품이 내장</strong>되어 있으며, 추가·수정한 상품은 이 브라우저에 자동 저장됩니다. 다른 PC로 옮길 때는 아래 <strong>JSON 백업 / 불러오기</strong>를 사용하세요.
          </div>
          <details class="api-guide-details hidden" id="api-guide-details">
            <summary>오프라인 안내</summary>
            <div class="api-guide-body">
              <ol id="api-guide-list"></ol>
            </div>
          </details>
        </div>

        <!-- Hidden Online Auth Placeholders (Unused in Offline Standalone) -->
        <div class="admin-auth-box hidden" id="admin-auth-box">
          <div id="admin-login-view" class="hidden">
            <span class="api-badge" id="admin-status-badge">오프라인</span>
            <form id="admin-login-form">
              <input type="password" id="admin-password-input" autocomplete="off" />
              <button type="submit" id="admin-login-btn">로그인</button>
            </form>
            <details class="hidden" id="admin-setup-guide"><ol id="admin-setup-guide-list"></ol></details>
          </div>
          <div id="admin-active-view" class="hidden">
            <button type="button" id="admin-logout-btn">로그아웃</button>
          </div>
        </div>

        <div class="photo-admin-box hidden" id="dict-legacy-migrate-box">
          <span id="dict-legacy-count">0</span>
          <button type="button" id="dict-legacy-dismiss-btn">숨기기</button>
          <button type="button" id="dict-legacy-migrate-btn">옮기기</button>
        </div>

        <!-- Offline Product Registration Form -->
        <div class="rule-form-box" id="dict-admin-form-box">
          <div class="section-head">
            <h3 class="section-title" id="dict-form-heading">상품 등록 / 수정 (오프라인 사전)</h3>
            <div class="chip-row">
              <button type="button" class="chip accent" id="dict-open-photo-btn">사진으로 인식</button>
              <button type="button" class="btn-ghost btn-sm hidden" id="dict-cancel-edit-btn">취소</button>
            </div>
          </div>

          <div class="field">
            <div class="field-label-row">
              <label for="dict-code-input">상품 바코드 번호</label>
              <button type="button" class="chip hidden" id="dict-lookup-btn">사전 조회</button>
            </div>
            <input type="text" id="dict-code-input" class="input mono" placeholder="예: 8801069176741 또는 PL02002002347" spellcheck="false" autocomplete="off" />
          </div>

          <div class="field">
            <label for="dict-name-input">상품명 (바코드에 자동 표시 · 수정 불가)</label>
            <input type="text" id="dict-name-input" class="input" placeholder="예: 곰곰 얼음, 3kg, 1개" autocomplete="off" />
          </div>

          <button type="button" class="btn btn-primary" id="dict-save-btn">오프라인 사전에 저장</button>
        </div>

        <!-- Bulk Import -->
        <details class="panel-details" id="dict-admin-bulk-box">
          <summary>
            <span>엑셀 · CSV 여러 개 한 번에 등록</span>
            <svg class="chevron" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9"></polyline>
            </svg>
          </summary>
          <div class="details-body" style="margin-top: 8px; gap: 8px;">
            <textarea id="dict-bulk-input" class="textarea compact mono" placeholder="엑셀(바코드 / 상품명 2열) 복사·붙여넣기 또는 쉼표(,)로 입력&#10;예:&#10;8809142463214, 오늘차림 한돈 양념 불고기&#10;PL02002002347, 곰곰 얼음, 3kg, 1개"></textarea>
            <button type="button" class="btn btn-sm btn-primary" id="dict-bulk-save-btn">오프라인 사전에 일괄 저장</button>
          </div>
        </details>

        <!-- Product List -->
        <div class="field" style="gap: 8px;">
          <div class="field-label-row">
            <label style="font-size: 13px; color: var(--ink);">등록된 상품 (<span id="dict-list-count">{n_items}</span>개)</label>
            <input type="text" id="dict-search-input" class="input" placeholder="바코드·상품명 검색..." style="width: 170px; padding: 5px 9px; font-size: 12px;" />
          </div>
          <div class="dict-list" id="dict-list"></div>
        </div>
      </div>

      <div class="drawer-footer" id="dict-admin-footer">
        <div style="display: flex; gap: 6px; flex-wrap: wrap;">
          <button type="button" class="btn btn-sm" id="dict-export-csv-btn">CSV 내보내기</button>
          <button type="button" class="btn btn-sm" id="dict-export-json-btn">JSON 백업</button>
          <label class="btn btn-sm" for="dict-import-input" style="cursor: pointer;">불러오기</label>
          <input type="file" id="dict-import-input" accept=".json,.csv,.tsv,.txt" class="hidden" />
          <button type="button" class="btn btn-sm" id="dict-restore-embedded-btn" title="파일에 기본 내장된 {n_items}개 상품을 다시 복원합니다">기본 {n_items}개 복원</button>
        </div>
        <button type="button" class="btn btn-sm btn-danger-soft" id="dict-clear-all-btn">전체 비우기</button>
      </div>
    </div>
  </div>"""

    html = replace_once(html, old_dict_drawer, new_dict_drawer, "dict-drawer-markup")

    # 8. Photo Scan Modal copy cleanup
    html = replace_once(
        html,
        """        <div class="photo-result-status" id="photo-scan-status">
          쿠팡 상품 캡처 사진이나 바코드 사진을 선택하면 숫자를 자동 인식하고 상품명까지 조회합니다.
        </div>

        <div class="field">
          <div class="field-label-row">
            <label for="photo-code-input">인식된 바코드 번호</label>
            <button type="button" class="chip" id="photo-lookup-btn">상품명 재조회</button>
          </div>
          <input type="text" id="photo-code-input" class="input mono" placeholder="예: 8809143483218" spellcheck="false" autocomplete="off" />
        </div>

        <div class="field">
          <label>인식된 상품명 (바코드에 자동 적용 · 수정 불가)</label>
          <div id="photo-name-readonly" class="product-readonly-box empty">
            <div class="product-readonly-main">
              <span aria-hidden="true">🔒</span>
              <span id="photo-name-readonly-text">사진을 선택하면 상품명이 자동으로 조회됩니다.</span>
            </div>
            <span id="photo-name-readonly-source" class="dict-source hidden"></span>
          </div>
        </div>

        <!-- Admin-only Manual Registration inside Photo Modal -->
        <div id="photo-admin-register-box" class="photo-admin-box hidden">
          <label for="photo-admin-name-input" style="font-size: 12px; font-weight: 700; color: #1d4ed8;">🔓 관리자 전용: 미등록 상품명 수동 등록 / 수정</label>
          <div style="display: flex; gap: 6px;">
            <input type="text" id="photo-admin-name-input" class="input" placeholder="상품명 입력 후 저장 (모든 사용자에게 자동 적용)" autocomplete="off" style="flex: 1;" />
            <button type="button" class="btn btn-sm btn-primary" id="photo-admin-save-btn" style="white-space: nowrap;">공용 저장</button>
          </div>
        </div>""",
        """        <div class="photo-result-status" id="photo-scan-status">
          쿠팡 상품 캡처 사진이나 바코드 사진을 선택하면 오프라인으로 숫자를 인식하고 내장 상품 사전에서 상품명을 찾습니다.
        </div>

        <div class="field">
          <div class="field-label-row">
            <label for="photo-code-input">인식된 바코드 번호</label>
            <button type="button" class="chip" id="photo-lookup-btn">사전 재조회</button>
          </div>
          <input type="text" id="photo-code-input" class="input mono" placeholder="예: 8801069176741" spellcheck="false" autocomplete="off" />
        </div>

        <div class="field">
          <label>인식된 상품명 (바코드에 자동 적용 · 수정 불가)</label>
          <div id="photo-name-readonly" class="product-readonly-box empty">
            <div class="product-readonly-main">
              <span aria-hidden="true">🔒</span>
              <span id="photo-name-readonly-text">사진을 선택하면 오프라인 사전에서 상품명을 자동으로 찾습니다.</span>
            </div>
            <span id="photo-name-readonly-source" class="dict-source hidden"></span>
          </div>
        </div>

        <!-- Offline Manual Registration inside Photo Modal -->
        <div id="photo-admin-register-box" class="photo-admin-box">
          <label for="photo-admin-name-input" style="font-size: 12px; font-weight: 700; color: #1d4ed8;">오프라인 사전에 상품명 직접 등록 / 수정</label>
          <div style="display: flex; gap: 6px;">
            <input type="text" id="photo-admin-name-input" class="input" placeholder="상품명 입력 후 저장 (이 기기 오프라인 사전에 저장)" autocomplete="off" style="flex: 1;" />
            <button type="button" class="btn btn-sm btn-primary" id="photo-admin-save-btn" style="white-space: nowrap;">사전에 저장</button>
          </div>
        </div>""",
        "photo-modal-markup",
    )

    # 9. Embed OFFLINE_STANDALONE, OFFLINE_DICT_KEY, EMBEDDED_OFFLINE_DICT & storage helpers
    html = replace_once(
        html,
        """      const STORAGE_KEY = 'dj1_barcode_studio_v31';
      const RECENT_KEY = 'dj1_barcode_recent_v31';
      const FAIL_LOG_KEY = 'dj1_tote_fail_log_v31';
      const LOOKUP_CACHE_KEY = 'dj1_lookup_cache_v2';""",
        f"""      const OFFLINE_STANDALONE = true;
      const STORAGE_KEY = 'dj1_barcode_studio_v31';
      const RECENT_KEY = 'dj1_barcode_recent_v31';
      const FAIL_LOG_KEY = 'dj1_tote_fail_log_v31';
      const LOOKUP_CACHE_KEY = 'dj1_lookup_cache_v2';
      const OFFLINE_DICT_KEY = 'dj1_offline_dict_v1';
      const EMBEDDED_OFFLINE_DICT = {embedded_json};

      function cloneEmbeddedOfflineDict() {{
        const out = {{}};
        Object.entries(EMBEDDED_OFFLINE_DICT).forEach(([code, info]) => {{
          out[code] = {{
            name: String((info && info.name) || ''),
            source: '오프라인 사전',
            updatedAt: Number((info && info.updatedAt) || 0) || Date.now()
          }};
        }});
        return out;
      }}

      function saveOfflineDict(dictObj) {{
        try {{
          localStorage.setItem(OFFLINE_DICT_KEY, JSON.stringify(dictObj || {{}}));
        }} catch (_e) {{}}
      }}

      function loadOfflineDict() {{
        try {{
          const raw = localStorage.getItem(OFFLINE_DICT_KEY);
          if (raw === null) {{
            const seeded = cloneEmbeddedOfflineDict();
            saveOfflineDict(seeded);
            return seeded;
          }}
          const parsed = JSON.parse(raw);
          if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {{
            return parsed;
          }}
        }} catch (_e) {{}}
        return cloneEmbeddedOfflineDict();
      }}""",
        "offline-dict-constants",
    )

    # 10. Initialize state.serverDict directly from loadOfflineDict() & isAdmin: true
    html = replace_once(
        html,
        """        serverDict: {},         // Shared admin-managed product dictionary from Cloudflare KV
        apiCache: loadApiCache(), // Read-only cache of external API lookup results
        apiStatus: {
          checked: false,
          foodApiConfigured: false,
          adminConfigured: false,
          kvConfigured: false,
          isAdmin: false,
          offline: false
        },""",
        """        serverDict: loadOfflineDict(), // 100% offline local product dictionary (seeded with built-in items)
        apiCache: {},                  // Unused in offline standalone mode
        apiStatus: {
          checked: true,
          foodApiConfigured: false,
          adminConfigured: false,
          kvConfigured: false,
          isAdmin: true,
          offline: true
        },""",
        "initial-offline-state",
    )

    # 11. Wire dictRestoreEmbeddedBtn into els
    html = replace_once(
        html,
        "        dictClearAllBtn: $('dict-clear-all-btn'),",
        "        dictRestoreEmbeddedBtn: $('dict-restore-embedded-btn'),\n"
        "        dictClearAllBtn: $('dict-clear-all-btn'),",
        "els-restore-btn",
    )

    # 12. Relabel singleAdminRegBtn text in renderPreview()
    html = replace_once(
        html,
        """            els.singleAdminRegBtn.textContent = productName ? '관리자 수정' : '+ 관리자 등록';""",
        """            els.singleAdminRegBtn.textContent = productName ? '상품 수정' : '+ 상품 등록';""",
        "single-admin-reg-label",
    )

    # 13. Keep "(오프라인)" suffix on browser tab title
    html = replace_once(
        html,
        "        document.title = s.siteTitle;",
        "        document.title = `${s.siteTitle} (오프라인)`;",
        "sync-title-offline",
    )
    html = replace_once(
        html,
        "        document.title = val;",
        "        document.title = `${val} (오프라인)`;",
        "input-title-offline",
    )

    # 14. Sample buttons use actual pre-embedded offline products!
    html = replace_once(
        html,
        """      function loadBatchProdSample() {
        const lines = [
          '8801043014830',
          '8801056070809, A구역',
          '8801115114154'
        ].join('\\n');
        if (state.batchSubMode === 'split') {
          els.batchProdInput.value = lines;
        } else {
          els.batchInput.value = lines;
        }
        renderPreview();
      }

      function loadBatchMixSample() {
        if (state.batchSubMode === 'split') {
          els.batchToteInput.value = [
            '182-RCRT1-1-101, 대전1 A구역',
            '182-RCRT1-1-102, 대전1 B구역'
          ].join('\\n');
          els.batchProdInput.value = [
            '8801043014830',
            '8801056070809, 2박스'
          ].join('\\n');
        } else {
          els.batchInput.value = [
            '182-RCRT1-1-101, 대전1 A구역 토트',
            '182-RCRT1-1-102, 대전1 B구역 토트',
            '8801043014830',
            '8801056070809, 2박스'
          ].join('\\n');
        }
        renderPreview();
      }""",
        """      function loadBatchProdSample() {
        const lines = [
          'PL02002002347',
          '8801069176741, A구역',
          '8801007166452'
        ].join('\\n');
        if (state.batchSubMode === 'split') {
          els.batchProdInput.value = lines;
        } else {
          els.batchInput.value = lines;
        }
        renderPreview();
      }

      function loadBatchMixSample() {
        if (state.batchSubMode === 'split') {
          els.batchToteInput.value = [
            '182-RCRT1-1-101, 대전1 A구역',
            '182-RCRT1-1-102, 대전1 B구역'
          ].join('\\n');
          els.batchProdInput.value = [
            'PL02002002347',
            '8801069176741, 2박스'
          ].join('\\n');
        } else {
          els.batchInput.value = [
            '182-RCRT1-1-101, 대전1 A구역 토트',
            '182-RCRT1-1-102, 대전1 B구역 토트',
            'PL02002002347',
            '8801069176741, 2박스'
          ].join('\\n');
        }
        renderPreview();
      }""",
        "batch-sample-codes",
    )

    html = replace_once(
        html,
        """      els.singleSampleProd.addEventListener('click', () => {
        els.singleCode.value = '8801043014830';
        els.singleText.value = '';
        state.singleTextIsSample = false;
        state.singleProductName = window.location.protocol === 'file:' ? '신라면' : '';
        state.singleProductSource = window.location.protocol === 'file:' ? '예시' : '';
        singleScannerHook.syncValue();
        onSingleCodeChanged({ immediate: true });
        renderPreview();
      });""",
        """      els.singleSampleProd.addEventListener('click', () => {
        els.singleCode.value = '8801069176741';
        els.singleText.value = '';
        state.singleTextIsSample = false;
        state.singleProductName = '';
        state.singleProductSource = '';
        singleScannerHook.syncValue();
        onSingleCodeChanged({ immediate: true });
        renderPreview();
      });""",
        "single-sample-prod",
    )

    # 15. Damage lookup message cleanup
    html = replace_once(
        html,
        """          showToast('등록된 상품명이 없습니다. 바코드와 파손 사유로 바로 출력할 수 있습니다.', 'warn');""",
        """          showToast('오프라인 사전에 등록되지 않은 바코드입니다. 바코드와 파손 사유로 바로 출력하거나 상품 사전에서 등록할 수 있습니다.', 'warn');""",
        "damage-lookup-not-found",
    )

    # 16. Suppress bookmark prompt completely & strip online redirect/bookmark code
    bm_start = "      const BOOKMARK_STATE_KEY = 'dj1_bookmark_prompt_v1';"
    bm_end = "      /* =========================================================================\n       * 14B."
    s_idx = html.find(bm_start)
    e_idx = html.find(bm_end)
    if s_idx == -1 or e_idx == -1 or e_idx <= s_idx:
        raise RuntimeError("[suppress-bookmark-prompt] failed to locate initBookmarkPrompt block")
    html = (
        html[:s_idx]
        + "      function initBookmarkPrompt() { /* disabled in offline standalone edition */ }\n\n"
        + html[e_idx:]
    )

    # 17. Replace section 14B dictionary/network functions with 100% zero-network offline equivalents
    old_14b = """      function getKnownProduct(code) {
        const key = normalizeProductCode(code);
        if (!key) return null;
        const digitsOnly = key.replace(/[\\s-]/g, '');

        // Priority 1: Admin-registered shared dictionary (server KV)
        if (state.serverDict[key] && state.serverDict[key].name) {
          return { name: state.serverDict[key].name, source: '관리자 등록', fromServer: true };
        }
        if (digitsOnly && state.serverDict[digitsOnly] && state.serverDict[digitsOnly].name) {
          return { name: state.serverDict[digitsOnly].name, source: '관리자 등록', fromServer: true };
        }

        // Priority 2: Read-only external API lookup cache (식약처 / OpenFoodFacts)
        if (digitsOnly && state.apiCache[digitsOnly] && state.apiCache[digitsOnly].name) {
          return {
            name: state.apiCache[digitsOnly].name,
            source: state.apiCache[digitsOnly].source || '자동 조회',
            fromCache: true
          };
        }
        return null;
      }"""

    new_14b = """      function getKnownProduct(code) {
        const key = normalizeProductCode(code);
        if (!key) return null;
        const digitsOnly = key.replace(/[\\s-]/g, '');

        if (state.serverDict[key] && state.serverDict[key].name) {
          return { name: state.serverDict[key].name, source: '오프라인 사전', fromServer: true };
        }
        if (digitsOnly && state.serverDict[digitsOnly] && state.serverDict[digitsOnly].name) {
          return { name: state.serverDict[digitsOnly].name, source: '오프라인 사전', fromServer: true };
        }
        return null;
      }"""
    html = replace_once(html, old_14b, new_14b, "getKnownProduct")

    html = replace_once(
        html,
        """      function resetDictForm() {
        state.editingDictCode = null;
        if (els.dictFormHeading) els.dictFormHeading.textContent = '미등록 상품 수동 등록 / 수정 (관리자)';
        if (els.dictSaveBtn) els.dictSaveBtn.textContent = '공용 상품 사전에 저장';
        if (els.dictCancelEditBtn) els.dictCancelEditBtn.classList.add('hidden');
        if (els.dictCodeInput) els.dictCodeInput.value = '';
        if (els.dictNameInput) els.dictNameInput.value = '';
      }""",
        """      function resetDictForm() {
        state.editingDictCode = null;
        if (els.dictFormHeading) els.dictFormHeading.textContent = '상품 등록 / 수정 (오프라인 사전)';
        if (els.dictSaveBtn) els.dictSaveBtn.textContent = '오프라인 사전에 저장';
        if (els.dictCancelEditBtn) els.dictCancelEditBtn.classList.add('hidden');
        if (els.dictCodeInput) els.dictCodeInput.value = '';
        if (els.dictNameInput) els.dictNameInput.value = '';
      }""",
        "resetDictForm",
    )

    old_sync_open_render = """      function syncAdminUI() {
        const isAdmin = !!state.apiStatus.isAdmin;
        const adminConfigured = !!state.apiStatus.adminConfigured;
        const offline = !!state.apiStatus.offline;

        if (els.adminAuthBox) els.adminAuthBox.classList.toggle('unlocked', isAdmin);
        if (els.adminLoginView) els.adminLoginView.classList.toggle('hidden', isAdmin);
        if (els.adminActiveView) els.adminActiveView.classList.toggle('hidden', !isAdmin);

        if (els.adminStatusBadge) {
          if (offline) {
            els.adminStatusBadge.className = 'api-badge';
            els.adminStatusBadge.textContent = '로컬 모드';
          } else if (!adminConfigured) {
            els.adminStatusBadge.className = 'api-badge partial';
            els.adminStatusBadge.textContent = '비밀번호 미설정';
          } else {
            els.adminStatusBadge.className = 'api-badge';
            els.adminStatusBadge.textContent = '잠김';
          }
        }
        if (els.adminSetupGuide) {
          els.adminSetupGuide.classList.toggle('hidden', isAdmin || offline || adminConfigured);
        }

        if (els.dictAdminFormBox) els.dictAdminFormBox.classList.toggle('hidden', !isAdmin);
        if (els.dictAdminBulkBox) els.dictAdminBulkBox.classList.toggle('hidden', !isAdmin);
        if (els.dictAdminFooter) els.dictAdminFooter.classList.toggle('hidden', !isAdmin);
        if (els.photoAdminRegisterBox) els.photoAdminRegisterBox.classList.toggle('hidden', !isAdmin);

        if (els.dictLegacyMigrateBox) {
          const legacyEntries = isAdmin ? getLegacyLocalDictEntries() : [];
          if (legacyEntries.length > 0 && els.dictLegacyCount) {
            els.dictLegacyCount.textContent = String(legacyEntries.length);
            els.dictLegacyMigrateBox.classList.remove('hidden');
          } else {
            els.dictLegacyMigrateBox.classList.add('hidden');
          }
        }

        renderProductDictList();
        renderPreview();
      }

      function getLegacyLocalDictEntries() {
        try {
          const raw = localStorage.getItem('dj1_product_dict_v1');
          if (!raw) return [];
          const parsed = JSON.parse(raw);
          if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return [];
          const out = [];
          Object.entries(parsed).forEach(([k, v]) => {
            const code = normalizeProductCode(k);
            const name = typeof v === 'string' ? v.trim() : (v && typeof v.name === 'string' ? v.name.trim() : '');
            if (code && name) out.push({ code, name });
          });
          return out;
        } catch (_e) {
          return [];
        }
      }

      function openDictDrawer(prefillCode = '') {
        syncAdminUI();
        if (window.location.protocol !== 'file:') fetchSharedDict();
        els.dictBackdrop.classList.add('open');
        if (state.apiStatus.isAdmin && prefillCode && els.dictCodeInput) {
          els.dictCodeInput.value = prefillCode;
          const existing = state.serverDict[prefillCode];
          if (existing && existing.name) {
            state.editingDictCode = prefillCode;
            els.dictFormHeading.textContent = '상품 정보 수정 (관리자)';
            els.dictSaveBtn.textContent = '수정 저장';
            els.dictCancelEditBtn.classList.remove('hidden');
            els.dictNameInput.value = existing.name;
          }
          setTimeout(() => els.dictNameInput.focus(), 50);
        } else if (state.apiStatus.isAdmin && els.dictCodeInput) {
          setTimeout(() => els.dictCodeInput.focus(), 50);
        } else if (els.adminPasswordInput && state.apiStatus.adminConfigured) {
          setTimeout(() => els.adminPasswordInput.focus(), 50);
        }
      }

      function closeDictDrawer() {
        els.dictBackdrop.classList.remove('open');
        resetDictForm();
      }

      function renderProductDictList() {
        if (!els.dictList) return;
        const isAdmin = !!state.apiStatus.isAdmin;
        const q = (els.dictSearchInput ? els.dictSearchInput.value : '').trim().toLowerCase();
        const entries = Object.entries(state.serverDict)
          .sort((a, b) => (b[1].updatedAt || 0) - (a[1].updatedAt || 0));
        updateDictCountBadge();

        const filtered = q
          ? entries.filter(([code, info]) =>
              code.toLowerCase().includes(q) || (info.name || '').toLowerCase().includes(q)
            )
          : entries;

        els.dictList.innerHTML = '';
        if (filtered.length === 0) {
          const empty = document.createElement('div');
          empty.className = 'dict-empty';
          empty.textContent = entries.length === 0
            ? (isAdmin
                ? '등록된 공용 상품이 아직 없습니다. 위 관리자 등록 폼에서 미등록 바코드와 상품명을 추가하세요.'
                : '관리자가 수동 등록한 공용 상품이 아직 없습니다. 식약처·OpenFoodFacts 상품은 바코드 입력 시 자동 조회됩니다.')
            : '검색 조건에 맞는 상품이 없습니다.';
          els.dictList.appendChild(empty);
          return;
        }

        const frag = document.createDocumentFragment();
        filtered.slice(0, 150).forEach(([code, info]) => {
          const item = document.createElement('div');
          item.className = 'dict-item';
          const adminBtns = isAdmin
            ? `<button type="button" class="btn btn-sm" data-dict-edit="${escapeXml(code)}">수정</button>
               <button type="button" class="btn btn-sm btn-danger-soft" data-dict-del="${escapeXml(code)}">삭제</button>`
            : '';
          item.innerHTML = `
            <div class="dict-item-top">
              <span class="dict-code">${escapeXml(code)}</span>
              <span class="dict-source">🔒 관리자 등록</span>
            </div>
            <div class="dict-name">${escapeXml(info.name)}</div>
            <div class="dict-item-actions">
              <button type="button" class="btn btn-sm" data-dict-apply="${escapeXml(code)}">바코드 적용</button>
              ${adminBtns}
            </div>
          `;
          frag.appendChild(item);
        });
        els.dictList.appendChild(frag);
      }

      let usePhpApi = /(^|\\.)dothome\\.co\\.kr$/i.test(window.location.hostname);

      function buildApiUrl(route, query = '', forcePhp = usePhpApi) {
        if (forcePhp) {
          return `api.php?route=${encodeURIComponent(route)}${query ? '&' + query : ''}`;
        }
        return `/api/${route}${query ? '?' + query : ''}`;
      }

      async function apiFetch(route, query = '', init = {}) {
        const opts = {
          credentials: 'same-origin',
          ...init,
          headers: { Accept: 'application/json', ...(init.headers || {}) }
        };
        const res = await fetch(buildApiUrl(route, query, usePhpApi), opts);
        const ct = (res.headers.get('content-type') || '').toLowerCase();
        if (!usePhpApi && (res.status === 404 || res.status === 405 || !ct.includes('application/json'))) {
          try {
            const phpRes = await fetch(buildApiUrl(route, query, true), opts);
            const phpCt = (phpRes.headers.get('content-type') || '').toLowerCase();
            if (phpRes.ok || phpCt.includes('application/json')) {
              usePhpApi = true;
              return phpRes;
            }
          } catch (_e) {}
        }
        return res;
      }

      async function fetchSharedDict() {
        if (window.location.protocol === 'file:') return;
        try {
          const res = await apiFetch('dict');
          if (!res.ok) return;
          const data = await res.json();
          if (data && data.ok && data.items && typeof data.items === 'object') {
            state.serverDict = data.items;
            if (typeof data.kvConfigured === 'boolean') {
              state.apiStatus.kvConfigured = data.kvConfigured;
              updateApiStatusUI();
            }
            updateDictCountBadge();
            renderProductDictList();
            // Refresh current single barcode if it matches an updated server entry
            const curCode = normalizeProductCode(els.singleCode.value);
            if (curCode && !matchRule(curCode)) {
              const known = getKnownProduct(curCode);
              if (known && known.fromServer) {
                state.singleProductName = known.name;
                state.singleProductSource = known.source;
              }
            }
            renderPreview();
          }
        } catch (_e) {
          // Non-fatal in offline environments
        }
      }

      async function adminUpsertServerDict(payload) {
        if (!state.apiStatus.isAdmin) {
          showToast('관리자 로그인 후에만 등록할 수 있습니다.', 'error');
          return { ok: false };
        }
        try {
          const res = await apiFetch('dict', '', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
          });
          const data = await res.json().catch(() => ({}));
          if (res.status === 401) {
            state.apiStatus.isAdmin = false;
            syncAdminUI();
            showToast('관리자 세션이 만료되었습니다. 다시 로그인해 주세요.', 'error');
            return { ok: false };
          }
          if (!res.ok || !data.ok) {
            showToast(data.error || '저장에 실패했습니다.', 'error');
            return { ok: false };
          }
          state.serverDict = data.items || {};
          if (payload.code) purgeCodeFromCaches(payload.code);
          if (payload.prevCode) purgeCodeFromCaches(payload.prevCode);
          if (Array.isArray(payload.entries)) {
            payload.entries.forEach(r => r && r.code && purgeCodeFromCaches(r.code));
          }
          if (payload.clearAll || payload.replaceAll) {
            apiLookupMemoryCache.clear();
          }
          updateDictCountBadge();
          renderProductDictList();
          renderPreview();
          return data;
        } catch (_e) {
          showToast('서버와 통신하지 못했습니다.', 'error');
          return { ok: false };
        }
      }

      async function adminDeleteServerDict(code) {
        if (!state.apiStatus.isAdmin) {
          showToast('관리자 로그인 후에만 삭제할 수 있습니다.', 'error');
          return { ok: false };
        }
        try {
          const res = await apiFetch('dict/delete', '', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code })
          });
          const data = await res.json().catch(() => ({}));
          if (res.status === 401) {
            state.apiStatus.isAdmin = false;
            syncAdminUI();
            showToast('관리자 세션이 만료되었습니다. 다시 로그인해 주세요.', 'error');
            return { ok: false };
          }
          if (!res.ok || !data.ok) {
            showToast(data.error || '삭제에 실패했습니다.', 'error');
            return { ok: false };
          }
          state.serverDict = data.items || {};
          purgeCodeFromCaches(code);
          if (normalizeProductCode(els.singleCode.value) === code) {
            state.singleProductName = '';
            state.singleProductSource = '';
          }
          updateDictCountBadge();
          renderProductDictList();
          renderPreview();
          return data;
        } catch (_e) {
          showToast('서버와 통신하지 못했습니다.', 'error');
          return { ok: false };
        }
      }

      function parseBulkProductEntries(rawText) {
        const lines = String(rawText || '').split(/\\r?\\n/);
        const entries = [];
        lines.forEach((rawLine, idx) => {
          const line = rawLine.trim();
          if (!line) return;
          const cols = parseBatchLine(line);
          const code = normalizeProductCode(cols[0]);
          const name = String(cols[1] || '').trim();
          if (!code || !name) return;
          if (idx === 0 && (code === '바코드' || code.toLowerCase() === 'barcode' || code.toLowerCase() === 'code')) return;
          entries.push({ code, name });
        });
        return entries;
      }

      async function checkLookupApiStatus() {
        if (window.location.protocol === 'file:') {
          state.apiStatus = {
            checked: true,
            foodApiConfigured: false,
            adminConfigured: false,
            kvConfigured: false,
            isAdmin: false,
            backend: '',
            offline: true
          };
          updateApiStatusUI();
          syncAdminUI();
          return;
        }
        try {
          const res = await apiFetch('status');
          if (!res.ok) throw new Error('status');
          const data = await res.json();
          state.apiStatus = {
            checked: true,
            foodApiConfigured: !!data.foodApiConfigured,
            adminConfigured: !!data.adminConfigured,
            kvConfigured: !!data.kvConfigured,
            isAdmin: !!data.isAdmin,
            backend: data.backend || (usePhpApi ? 'dothome-php' : 'cloudflare'),
            offline: false
          };
        } catch (_e) {
          state.apiStatus = {
            checked: true,
            foodApiConfigured: false,
            adminConfigured: false,
            kvConfigured: false,
            isAdmin: false,
            backend: '',
            offline: true
          };
        }
        updateApiStatusUI();
        syncAdminUI();
      }

      function updateApiStatusUI() {
        if (!els.apiStatusBadge || !els.apiStatusDesc) return;
        const isDothomeBackend = state.apiStatus.backend === 'dothome-php' || usePhpApi || /(^|\\.)dothome\\.co\\.kr$/i.test(window.location.hostname);

        const apiGuideList = $('api-guide-list');
        const adminGuideList = $('admin-setup-guide-list');
        if (apiGuideList) {
          apiGuideList.innerHTML = isDothomeBackend
            ? `<li><strong>식품안전나라 OpenAPI</strong>(foodsafetykorea.go.kr)에서 무료 인증키를 발급받습니다. (서비스: <code>C005</code> 바코드연계제품정보)</li>
               <li>닷홈 FTP의 <code>/html/config.php</code> 파일에서 <code>FOOD_API_KEY</code> 항목에 인증키를 넣고 저장합니다.</li>
               <li>새로고침하면 식약처 국내 식품 DB 자동 조회가 즉시 활성화됩니다.</li>`
            : `<li><strong>식품안전나라 OpenAPI</strong>(foodsafetykorea.go.kr)에서 무료 인증키를 발급받습니다. (서비스: <code>C005</code> 바코드연계제품정보)</li>
               <li>Cloudflare 대시보드 → <strong>coupang-barcode → Settings → Variables and Secrets → + Add</strong>로 이동합니다.</li>
               <li>변수 이름에 <code>FOOD_API_KEY</code>, 값에 발급받은 인증키를 넣고 저장하면 즉시 활성화됩니다.</li>`;
        }
        if (adminGuideList) {
          adminGuideList.innerHTML = isDothomeBackend
            ? `<li>닷홈 FTP의 <code>/html/config.php</code> 파일을 메모장 등으로 엽니다.</li>
               <li><code>ADMIN_PASSWORD</code> 항목에 원하는 관리자 비밀번호를 입력하고 저장·업로드하면 즉시 활성화됩니다.</li>`
            : `<li>Cloudflare 대시보드 → <strong>coupang-barcode → Settings → Variables and Secrets → + Add</strong></li>
               <li>Type: <code>Secret</code>, Variable name: <code>ADMIN_PASSWORD</code>, Value: 원하는 관리자 비밀번호 입력 후 <strong>Save</strong></li>`;
        }

        if (state.apiStatus.offline) {
          els.apiStatusBadge.className = 'api-badge';
          els.apiStatusBadge.textContent = '로컬 모드';
          els.apiStatusDesc.innerHTML = '로컬 파일 실행 중에는 서버 API가 비활성화됩니다. <code>coupang-barcode.link</code> 배포 주소에서 식약처 API 및 공용 상품 사전이 동작합니다.';
          return;
        }
        if (state.apiStatus.foodApiConfigured) {
          els.apiStatusBadge.className = 'api-badge connected';
          els.apiStatusBadge.textContent = state.apiStatus.kvConfigured ? '식약처 · 공용 사전 연결됨' : '식약처 API 연결됨';
          els.apiStatusDesc.innerHTML = '<strong>① 관리자 공용 사전 → ② 식약처(C005/I2570) → ③ OpenFoodFacts</strong> 순서로 상품명을 자동 조회해 바코드에 직접 적용합니다. (상품명 수정 불가)';
          if (els.apiGuideDetails) els.apiGuideDetails.classList.add('hidden');
        } else {
          els.apiStatusBadge.className = 'api-badge partial';
          els.apiStatusBadge.textContent = '식약처 키 미설정 · OpenFoodFacts 활성';
          const whereText = isDothomeBackend ? '닷홈 <code>config.php</code>에' : 'Cloudflare에';
          els.apiStatusDesc.innerHTML = `현재 <strong>공용 상품 사전 + OpenFoodFacts</strong>가 동작 중입니다. ${whereText} <code>FOOD_API_KEY</code>를 넣으면 <strong>식약처 국내 식품 DB</strong>까지 자동 조회됩니다.`;
          if (els.apiGuideDetails) els.apiGuideDetails.classList.remove('hidden');
        }
      }

      const apiLookupMemoryCache = new Map();

      async function lookupOpenFoodFactsDirect(code) {
        try {
          const controller = new AbortController();
          const t = setTimeout(() => controller.abort(), 4500);
          const res = await fetch(`https://world.openfoodfacts.org/api/v2/product/${encodeURIComponent(code)}.json?fields=product_name_ko,product_name,brands,quantity`, {
            headers: { Accept: 'application/json' },
            signal: controller.signal
          });
          clearTimeout(t);
          if (!res.ok) return null;
          const data = await res.json();
          if (!data || data.status !== 1 || !data.product) return null;
          const p = data.product;
          let name = String(p.product_name_ko || p.product_name || '').replace(/\\s+/g, ' ').trim();
          if (!name) return null;
          const qty = String(p.quantity || '').replace(/\\s+/g, ' ').trim();
          if (qty && !name.toLowerCase().includes(qty.toLowerCase())) name = `${name} ${qty}`;
          return { name, brand: String(p.brands || '').trim(), source: 'OpenFoodFacts' };
        } catch (_e) {
          return null;
        }
      }

      async function lookupProductByCode(rawCode, opts = {}) {
        const code = normalizeProductCode(rawCode);
        if (!code) return { found: false, reason: '바코드를 먼저 입력해 주세요.' };

        const digits = code.replace(/[\\s-]/g, '');

        if (!opts.skipDict) {
          const known = getKnownProduct(code);
          if (known && (known.fromServer || !opts.bypassCache)) {
            return { found: true, code, name: known.name, source: known.source, fromDict: true };
          }
        }

        if (window.location.protocol === 'file:') {
          return { found: false, code, reason: '로컬 파일 모드에서는 외부 조회를 사용할 수 없습니다.' };
        }

        const queryCode = isNumericProductBarcode(code) ? digits : code;
        if (!opts.bypassCache && apiLookupMemoryCache.has(queryCode)) {
          return apiLookupMemoryCache.get(queryCode);
        }

        try {
          const res = await apiFetch('lookup', `code=${encodeURIComponent(queryCode)}`);
          if (!res.ok) throw new Error('HTTP ' + res.status);
          const data = await res.json();
          if (data && typeof data.foodApiConfigured === 'boolean') {
            state.apiStatus.foodApiConfigured = data.foodApiConfigured;
            state.apiStatus.offline = false;
            updateApiStatusUI();
          }
          if (data && data.found && data.name) {
            const out = {
              found: true,
              code: data.code || queryCode,
              name: data.name,
              brand: data.brand || '',
              source: data.source || '자동 조회',
              foodApiConfigured: !!data.foodApiConfigured
            };
            apiLookupMemoryCache.set(queryCode, out);
            if (out.source === '관리자 등록') {
              state.serverDict[out.code] = { name: out.name, source: '관리자 등록', updatedAt: Date.now() };
              updateDictCountBadge();
            } else if (isNumericProductBarcode(out.code)) {
              cacheExternalLookup(out.code, out.name, out.source);
            }
            return out;
          }

          // Fallback to browser-side OpenFoodFacts if host outbound firewall blocked external APIs
          if (data && data.outboundBlocked && isNumericProductBarcode(queryCode)) {
            const offDirect = await lookupOpenFoodFactsDirect(queryCode);
            if (offDirect && offDirect.name) {
              const out = {
                found: true,
                code: queryCode,
                name: offDirect.name,
                brand: offDirect.brand,
                source: offDirect.source,
                foodApiConfigured: !!data.foodApiConfigured
              };
              apiLookupMemoryCache.set(queryCode, out);
              cacheExternalLookup(queryCode, out.name, out.source);
              return out;
            }
          }

          const miss = {
            found: false,
            code: queryCode,
            foodApiConfigured: !!(data && data.foodApiConfigured),
            warning: data && data.warning ? data.warning : '',
            reason: data && data.reason ? data.reason : ''
          };
          apiLookupMemoryCache.set(queryCode, miss);
          return miss;
        } catch (_e) {
          return { found: false, code: queryCode, reason: '조회 서버와 통신하지 못했습니다.' };
        }
      }"""

    new_sync_open_render = f"""      function syncAdminUI() {{
        state.apiStatus.isAdmin = true;
        if (els.adminAuthBox) els.adminAuthBox.classList.add('hidden');
        if (els.dictLegacyMigrateBox) els.dictLegacyMigrateBox.classList.add('hidden');
        if (els.dictAdminFormBox) els.dictAdminFormBox.classList.remove('hidden');
        if (els.dictAdminBulkBox) els.dictAdminBulkBox.classList.remove('hidden');
        if (els.dictAdminFooter) els.dictAdminFooter.classList.remove('hidden');
        if (els.photoAdminRegisterBox) els.photoAdminRegisterBox.classList.remove('hidden');
        renderProductDictList();
        renderPreview();
      }}

      function getLegacyLocalDictEntries() {{
        return [];
      }}

      function openDictDrawer(prefillCode = '') {{
        syncAdminUI();
        els.dictBackdrop.classList.add('open');
        if (prefillCode && els.dictCodeInput) {{
          els.dictCodeInput.value = prefillCode;
          const existing = state.serverDict[prefillCode];
          if (existing && existing.name) {{
            state.editingDictCode = prefillCode;
            els.dictFormHeading.textContent = '상품 정보 수정';
            els.dictSaveBtn.textContent = '수정 저장';
            els.dictCancelEditBtn.classList.remove('hidden');
            els.dictNameInput.value = existing.name;
          }}
          setTimeout(() => els.dictNameInput.focus(), 50);
        }} else if (els.dictCodeInput) {{
          setTimeout(() => els.dictCodeInput.focus(), 50);
        }}
      }}

      function closeDictDrawer() {{
        els.dictBackdrop.classList.remove('open');
        resetDictForm();
      }}

      function renderProductDictList() {{
        if (!els.dictList) return;
        const q = (els.dictSearchInput ? els.dictSearchInput.value : '').trim().toLowerCase();
        const entries = Object.entries(state.serverDict)
          .sort((a, b) => (b[1].updatedAt || 0) - (a[1].updatedAt || 0));
        updateDictCountBadge();

        const filtered = q
          ? entries.filter(([code, info]) =>
              code.toLowerCase().includes(q) || (info.name || '').toLowerCase().includes(q)
            )
          : entries;

        els.dictList.innerHTML = '';
        if (filtered.length === 0) {{
          const empty = document.createElement('div');
          empty.className = 'dict-empty';
          empty.textContent = entries.length === 0
            ? '등록된 상품이 없습니다. 위에서 직접 추가하거나 아래 "기본 {n_items}개 복원" 버튼을 눌러 복원할 수 있습니다.'
            : '검색 조건에 맞는 상품이 없습니다.';
          els.dictList.appendChild(empty);
          return;
        }}

        const frag = document.createDocumentFragment();
        filtered.slice(0, 300).forEach(([code, info]) => {{
          const item = document.createElement('div');
          item.className = 'dict-item';
          item.innerHTML = `
            <div class="dict-item-top">
              <span class="dict-code">${{escapeXml(code)}}</span>
              <span class="dict-source">🔒 오프라인 사전</span>
            </div>
            <div class="dict-name">${{escapeXml(info.name)}}</div>
            <div class="dict-item-actions">
              <button type="button" class="btn btn-sm" data-dict-apply="${{escapeXml(code)}}">바코드 적용</button>
              <button type="button" class="btn btn-sm" data-dict-edit="${{escapeXml(code)}}">수정</button>
              <button type="button" class="btn btn-sm btn-danger-soft" data-dict-del="${{escapeXml(code)}}">삭제</button>
            </div>
          `;
          frag.appendChild(item);
        }});
        els.dictList.appendChild(frag);
      }}

      async function fetchSharedDict() {{
        state.serverDict = loadOfflineDict();
        updateDictCountBadge();
        renderProductDictList();
        const curCode = normalizeProductCode(els.singleCode.value);
        if (curCode && !matchRule(curCode)) {{
          const known = getKnownProduct(curCode);
          if (known) {{
            state.singleProductName = known.name;
            state.singleProductSource = known.source;
          }}
        }}
        const curDamage = normalizeProductCode(els.damageCode.value);
        if (curDamage && !matchRule(curDamage)) {{
          const known = getKnownProduct(curDamage);
          if (known) {{
            state.damageProductName = known.name;
            state.damageProductSource = known.source;
          }}
        }}
        renderPreview();
      }}

      async function adminUpsertServerDict(payload) {{
        const next = {{ ...state.serverDict }};
        let changed = 0;

        if (payload && payload.clearAll) {{
          changed = Object.keys(next).length;
          Object.keys(next).forEach(k => delete next[k]);
        }} else if (payload && Array.isArray(payload.entries)) {{
          if (payload.replaceAll) {{
            Object.keys(next).forEach(k => delete next[k]);
          }}
          const now = Date.now();
          payload.entries.forEach((row) => {{
            const code = normalizeProductCode(row && row.code);
            const name = String((row && row.name) || '').trim();
            if (!code || !name) return;
            next[code] = {{ name, source: '오프라인 사전', updatedAt: now }};
            changed++;
          }});
        }} else if (payload && payload.code && payload.name) {{
          const code = normalizeProductCode(payload.code);
          const name = String(payload.name || '').trim();
          const prevCode = normalizeProductCode(payload.prevCode || '');
          if (!code || !name) {{
            showToast('바코드 번호와 상품명을 모두 입력해 주세요.', 'error');
            return {{ ok: false }};
          }}
          if (prevCode && prevCode !== code) delete next[prevCode];
          next[code] = {{ name, source: '오프라인 사전', updatedAt: Date.now() }};
          changed = 1;
        }} else {{
          return {{ ok: false }};
        }}

        state.serverDict = next;
        saveOfflineDict(state.serverDict);
        if (payload && payload.code) purgeCodeFromCaches(payload.code);
        if (payload && payload.prevCode) purgeCodeFromCaches(payload.prevCode);
        if (payload && Array.isArray(payload.entries)) {{
          payload.entries.forEach(r => r && r.code && purgeCodeFromCaches(r.code));
        }}
        if (payload && (payload.clearAll || payload.replaceAll)) {{
          apiLookupMemoryCache.clear();
          state.singleProductName = '';
          state.singleProductSource = '';
          state.damageProductName = '';
          state.damageProductSource = '';
        }}
        const curSingle = normalizeProductCode(els.singleCode.value);
        if (curSingle && !matchRule(curSingle)) {{
          const k = getKnownProduct(curSingle);
          state.singleProductName = k ? k.name : '';
          state.singleProductSource = k ? k.source : '';
        }}
        const curDamage = normalizeProductCode(els.damageCode.value);
        if (curDamage && !matchRule(curDamage)) {{
          const k = getKnownProduct(curDamage);
          state.damageProductName = k ? k.name : '';
          state.damageProductSource = k ? k.source : '';
        }}
        updateDictCountBadge();
        renderProductDictList();
        renderPreview();
        return {{ ok: true, items: state.serverDict, count: Object.keys(state.serverDict).length, changed }};
      }}

      async function adminDeleteServerDict(code) {{
        const key = normalizeProductCode(code);
        if (!key) return {{ ok: false }};
        const next = {{ ...state.serverDict }};
        delete next[key];
        state.serverDict = next;
        saveOfflineDict(state.serverDict);
        purgeCodeFromCaches(key);
        if (normalizeProductCode(els.singleCode.value) === key) {{
          state.singleProductName = '';
          state.singleProductSource = '';
        }}
        if (normalizeProductCode(els.damageCode.value) === key) {{
          state.damageProductName = '';
          state.damageProductSource = '';
        }}
        updateDictCountBadge();
        renderProductDictList();
        renderPreview();
        return {{ ok: true, items: state.serverDict, count: Object.keys(state.serverDict).length }};
      }}

      function parseBulkProductEntries(rawText) {{
        const lines = String(rawText || '').split(/\\r?\\n/);
        const entries = [];
        lines.forEach((rawLine, idx) => {{
          const line = rawLine.trim();
          if (!line) return;
          const cols = parseBatchLine(line);
          const code = normalizeProductCode(cols[0]);
          const name = String(cols[1] || '').trim();
          if (!code || !name) return;
          if (idx === 0 && (code === '바코드' || code.toLowerCase() === 'barcode' || code.toLowerCase() === 'code')) return;
          entries.push({{ code, name }});
        }});
        return entries;
      }}

      async function checkLookupApiStatus() {{
        state.apiStatus = {{
          checked: true,
          foodApiConfigured: false,
          adminConfigured: false,
          kvConfigured: false,
          isAdmin: true,
          backend: 'offline-standalone',
          offline: true
        }};
        updateApiStatusUI();
        syncAdminUI();
      }}

      function updateApiStatusUI() {{
        if (!els.apiStatusBadge || !els.apiStatusDesc) return;
        els.apiStatusBadge.className = 'api-badge connected';
        els.apiStatusBadge.textContent = '오프라인 100% 동작';
        els.apiStatusDesc.innerHTML = '인터넷 연결 없이 이 기기에서 바로 동작합니다. <strong>기본 {n_items}개 상품이 내장</strong>되어 있으며, 추가·수정한 상품은 이 브라우저에 자동 저장됩니다. 다른 PC로 옮길 때는 아래 <strong>JSON 백업 / 불러오기</strong>를 사용하세요.';
        if (els.apiGuideDetails) els.apiGuideDetails.classList.add('hidden');
      }}

      const apiLookupMemoryCache = new Map();

      async function lookupProductByCode(rawCode, opts = {{}}) {{
        const code = normalizeProductCode(rawCode);
        if (!code) return {{ found: false, reason: '바코드를 먼저 입력해 주세요.' }};
        const known = getKnownProduct(code);
        if (known) {{
          return {{ found: true, code, name: known.name, source: known.source, fromDict: true }};
        }}
        return {{ found: false, code, reason: '오프라인 사전에 등록되지 않은 바코드입니다.' }};
      }}"""

    html = replace_once(html, old_sync_open_render, new_sync_open_render, "dict-offline-engine")

    # 18. Single / Damage / Batch / Photo lookup UI messages (clean offline Korean copy)
    html = replace_once(
        html,
        """        if (!isNumericProductBarcode(code) || window.location.protocol === 'file:') return;
        const reqSeq = ++damageLookupSeq;""",
        """        if (OFFLINE_STANDALONE || !isNumericProductBarcode(code)) return;
        const reqSeq = ++damageLookupSeq;""",
        "damage-skip-remote-lookup",
    )
    html = replace_once(
        html,
        """        if (!isNumericProductBarcode(code) || window.location.protocol === 'file:') return;

        const reqSeq = ++singleLookupSeq;""",
        """        if (OFFLINE_STANDALONE || !isNumericProductBarcode(code)) return;

        const reqSeq = ++singleLookupSeq;""",
        "single-skip-remote-lookup",
    )
    html = replace_once(
        html,
        """          if (res.warning) {
            showToast(`식약처 API 오류: ${res.warning}`, 'warn');
          } else if (state.apiStatus.isAdmin) {
            showToast('등록된 상품명이 없습니다. "+ 관리자 등록" 버튼으로 수동 등록할 수 있습니다.', 'warn');
          } else {
            showToast('등록된 상품명이 없습니다. 미등록 바코드 수동 등록은 관리자만 가능합니다.', 'warn');
          }""",
        """          showToast('오프라인 사전에 없는 바코드입니다. "+ 상품 등록" 버튼으로 바로 등록할 수 있습니다.', 'warn');""",
        "single-lookup-miss-toast",
    )
    html = replace_once(
        html,
        """          : `${list.length}건 중 조회된 상품명이 없습니다. (미등록 상품 등록은 관리자만 가능)`,""",
        """          : `${list.length}건 중 오프라인 사전에 등록된 상품명이 없습니다.`,""",
        "batch-lookup-miss-toast",
    )
    html = replace_once(
        html,
        """          els.photoNameReadonlyText.textContent = code
            ? '등록된 상품명이 없습니다. (미등록 상품 수동 등록은 관리자만 가능)'
            : '사진을 선택하면 상품명이 자동으로 조회됩니다.';""",
        """          els.photoNameReadonlyText.textContent = code
            ? '오프라인 사전에 없는 상품입니다. 아래 입력칸에서 상품명을 바로 등록할 수 있습니다.'
            : '사진을 선택하면 오프라인 사전에서 상품명을 자동으로 찾습니다.';""",
        "photo-readonly-empty-text",
    )
    html = replace_once(
        html,
        """            state.apiStatus.isAdmin
              ? `바코드 인식 완료 (${code})${fromCrop ? ' [영역 스캔]' : ''}. 미등록 상품입니다 — 아래 관리자 칸에서 수동 등록할 수 있습니다.`
              : `바코드 인식 완료 (${code})${fromCrop ? ' [영역 스캔]' : ''}. 등록된 상품명이 없어 바코드 번호만 적용됩니다.`,""",
        """            `바코드 인식 완료 (${code})${fromCrop ? ' [영역 스캔]' : ''}. 오프라인 사전에 없는 상품입니다 — 아래 입력칸에서 바로 등록할 수 있습니다.`,""",
        "photo-detected-unregistered-text",
    )

    # 19. Remove unused online admin login/logout handlers & wire restore-embedded button + clean offline toasts
    old_init_handlers = """        // Admin Login / Logout
        els.adminLoginForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          const password = els.adminPasswordInput.value.trim();
          if (!password) { showToast('관리자 비밀번호를 입력해 주세요.', 'error'); els.adminPasswordInput.focus(); return; }
          els.adminLoginBtn.disabled = true;
          els.adminLoginBtn.textContent = '확인 중...';
          try {
            const res = await apiFetch('admin/login', '', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ password })
            });
            const data = await res.json().catch(() => ({}));
            if (res.ok && data.ok) {
              els.adminPasswordInput.value = '';
              state.apiStatus.isAdmin = true;
              state.apiStatus.adminConfigured = true;
              syncAdminUI();
              fetchSharedDict();
              showToast('관리자 모드로 로그인되었습니다.');
            } else {
              showToast(data.error || '관리자 로그인에 실패했습니다.', 'error');
              els.adminPasswordInput.select();
            }
          } catch (_e) {
            showToast('서버와 통신하지 못했습니다.', 'error');
          } finally {
            els.adminLoginBtn.disabled = false;
            els.adminLoginBtn.textContent = '관리자 로그인';
          }
        });

        els.adminLogoutBtn.addEventListener('click', async () => {
          try {
            await apiFetch('admin/logout', '', { method: 'POST' });
          } catch (_e) {}
          state.apiStatus.isAdmin = false;
          resetDictForm();
          syncAdminUI();
          showToast('관리자 모드에서 로그아웃했습니다.');
        });

        els.dictLegacyMigrateBtn.addEventListener('click', async () => {
          const entries = getLegacyLocalDictEntries();
          if (entries.length === 0) {
            els.dictLegacyMigrateBox.classList.add('hidden');
            return;
          }
          els.dictLegacyMigrateBtn.disabled = true;
          els.dictLegacyMigrateBtn.textContent = '공용 사전으로 옮기는 중...';
          const res = await adminUpsertServerDict({ entries });
          els.dictLegacyMigrateBtn.disabled = false;
          els.dictLegacyMigrateBtn.textContent = '공용 사전(서버)으로 한 번에 옮기기';
          if (res.ok) {
            try { localStorage.removeItem('dj1_product_dict_v1'); } catch (_e) {}
            els.dictLegacyMigrateBox.classList.add('hidden');
            showToast(`이전 버전 상품 ${res.changed}개를 공용 서버 사전으로 옮겼습니다!`);
          }
        });

        els.dictLegacyDismissBtn.addEventListener('click', () => {
          if (els.dictLegacyMigrateBox) els.dictLegacyMigrateBox.classList.add('hidden');
        });

        // Admin Dictionary Form Actions
        els.dictOpenPhotoBtn.addEventListener('click', openPhotoScanModal);
        els.dictCancelEditBtn.addEventListener('click', resetDictForm);
        els.dictLookupBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.dictCodeInput.value);
          if (!code) { showToast('바코드 번호를 먼저 입력해 주세요.', 'error'); return; }
          els.dictLookupBtn.textContent = '조회 중...';
          const res = await lookupProductByCode(code, { skipDict: true, bypassCache: true });
          els.dictLookupBtn.textContent = 'API 자동 조회';
          if (res.found) {
            els.dictNameInput.value = res.name;
            showToast(`${res.source}에서 상품명을 찾았습니다.`);
          } else {
            showToast('외부 DB에 등록되지 않은 상품입니다. 상품명을 직접 입력해 저장해 주세요.', 'warn');
          }
        });

        els.dictSaveBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.dictCodeInput.value);
          const name = els.dictNameInput.value.trim();
          if (!code || !name) { showToast('바코드 번호와 상품명을 모두 입력해 주세요.', 'error'); return; }
          els.dictSaveBtn.disabled = true;
          const prevCode = state.editingDictCode && state.editingDictCode !== code ? state.editingDictCode : '';
          const res = await adminUpsertServerDict({ code, name, prevCode });
          els.dictSaveBtn.disabled = false;
          if (res.ok) {
            if (normalizeProductCode(els.singleCode.value) === code) {
              state.singleProductName = name;
              state.singleProductSource = '관리자 등록';
              setSingleLookupPill('관리자 등록 적용됨');
              renderPreview();
            }
            resetDictForm();
            showToast(`공용 상품 사전에 저장되었습니다: ${name}`);
          }
        });

        els.dictBulkSaveBtn.addEventListener('click', async () => {
          const raw = els.dictBulkInput.value;
          if (!raw.trim()) { showToast('등록할 바코드와 상품명을 입력해 주세요.', 'error'); return; }
          const entries = parseBulkProductEntries(raw);
          if (entries.length === 0) {
            showToast('바코드와 상품명이 쉼표(,) 또는 탭으로 구분된 줄이 없습니다.', 'warn');
            return;
          }
          els.dictBulkSaveBtn.disabled = true;
          const res = await adminUpsertServerDict({ entries });
          els.dictBulkSaveBtn.disabled = false;
          if (res.ok) {
            els.dictBulkInput.value = '';
            showToast(`${res.changed}개 상품이 공용 사전에 저장되었습니다.`);
          }
        });

        els.dictSearchInput.addEventListener('input', renderProductDictList);

        els.dictList.addEventListener('click', async (e) => {
          const applyBtn = e.target.closest('[data-dict-apply]');
          if (applyBtn) {
            const code = applyBtn.dataset.dictApply;
            const info = state.serverDict[code];
            if (!info) return;
            clearTimeout(singleLookupTimer);
            singleLookupSeq++;
            switchMode('single');
            if (state.singleTextIsSample) {
              els.singleText.value = '';
              state.singleTextIsSample = false;
            }
            els.singleCode.value = code;
            state.singleProductName = info.name;
            state.singleProductSource = '관리자 등록';
            setSingleLookupPill('관리자 등록 적용됨');
            singleScannerHook.syncValue();
            renderPreview();
            closeDictDrawer();
            showToast(`"${info.name}" 바코드를 적용했습니다.`);
            return;
          }
          const editBtn = e.target.closest('[data-dict-edit]');
          if (editBtn && state.apiStatus.isAdmin) {
            const code = editBtn.dataset.dictEdit;
            const info = state.serverDict[code];
            if (!info) return;
            state.editingDictCode = code;
            els.dictFormHeading.textContent = '상품 정보 수정 (관리자)';
            els.dictSaveBtn.textContent = '수정 저장';
            els.dictCancelEditBtn.classList.remove('hidden');
            els.dictCodeInput.value = code;
            els.dictNameInput.value = info.name;
            els.dictNameInput.focus();
            return;
          }
          const delBtn = e.target.closest('[data-dict-del]');
          if (delBtn && state.apiStatus.isAdmin) {
            const code = delBtn.dataset.dictDel;
            const res = await adminDeleteServerDict(code);
            if (res.ok) showToast('공용 상품 사전에서 삭제했습니다.');
          }
        });

        // Admin Dictionary export / import / clear
        els.dictExportCsvBtn.addEventListener('click', () => {
          const entries = Object.entries(state.serverDict);
          if (entries.length === 0) { showToast('내보낼 상품이 없습니다.', 'error'); return; }
          const rows = [['바코드', '상품명', '출처']];
          entries.forEach(([c, info]) => {
            rows.push([
              `"${c.replace(/"/g, '""')}"`,
              `"${String(info.name || '').replace(/"/g, '""')}"`,
              '"관리자 등록"'
            ]);
          });
          const csv = '\\uFEFF' + rows.map(r => r.join(',')).join('\\r\\n');
          const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8;' }));
          triggerDownload(url, `product_dict_${entries.length}ea.csv`);
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          showToast('공용 상품 사전을 CSV로 저장했습니다.');
        });

        els.dictExportJsonBtn.addEventListener('click', () => {
          const entries = Object.keys(state.serverDict);
          if (entries.length === 0) { showToast('백업할 상품이 없습니다.', 'error'); return; }
          const url = URL.createObjectURL(new Blob([JSON.stringify(state.serverDict, null, 2)], { type: 'application/json' }));
          triggerDownload(url, `product_dict_${entries.length}ea.json`);
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          showToast('공용 상품 사전 JSON 백업 파일을 저장했습니다.');
        });

        els.dictImportInput.addEventListener('change', async (e) => {
          const file = e.target.files && e.target.files[0];
          if (!file) return;
          try {
            const buf = await file.arrayBuffer();
            let text;
            try {
              text = new TextDecoder('utf-8', { fatal: true }).decode(buf);
            } catch (_e) {
              text = new TextDecoder('euc-kr').decode(buf);
            }
            let entries = [];
            if (file.name.toLowerCase().endsWith('.json')) {
              const parsed = JSON.parse(text);
              if (!parsed || typeof parsed !== 'object') throw new Error('Invalid JSON');
              Object.entries(parsed).forEach(([k, v]) => {
                const code = normalizeProductCode(k);
                const name = typeof v === 'string' ? v.trim() : (v && typeof v.name === 'string' ? v.name.trim() : '');
                if (code && name) entries.push({ code, name });
              });
            } else {
              entries = parseBulkProductEntries(text);
            }
            if (entries.length === 0) {
              showToast('유효한 상품 목록을 찾지 못했습니다.', 'warn');
            } else {
              const res = await adminUpsertServerDict({ entries });
              if (res.ok) showToast(`파일에서 ${res.changed}개 상품을 공용 사전에 반영했습니다.`);
            }
          } catch (_e) {
            showToast('상품 사전 파일을 읽지 못했습니다.', 'error');
          }
          e.target.value = '';
        });

        els.dictClearAllBtn.addEventListener('click', async () => {
          const total = Object.keys(state.serverDict).length;
          if (total === 0) return;
          if (!window.confirm(`공용 상품 사전 ${total}건을 모두 삭제할까요? (모든 사용자에게 반영됩니다)`)) return;
          const res = await adminUpsertServerDict({ clearAll: true });
          if (res.ok) showToast('공용 상품 사전을 모두 비웠습니다.');
        });"""

    new_init_handlers = f"""        // Offline Dictionary Form Actions
        els.dictOpenPhotoBtn.addEventListener('click', openPhotoScanModal);
        els.dictCancelEditBtn.addEventListener('click', resetDictForm);

        els.dictSaveBtn.addEventListener('click', async () => {{
          const code = normalizeProductCode(els.dictCodeInput.value);
          const name = els.dictNameInput.value.trim();
          if (!code || !name) {{ showToast('바코드 번호와 상품명을 모두 입력해 주세요.', 'error'); return; }}
          els.dictSaveBtn.disabled = true;
          const prevCode = state.editingDictCode && state.editingDictCode !== code ? state.editingDictCode : '';
          const res = await adminUpsertServerDict({{ code, name, prevCode }});
          els.dictSaveBtn.disabled = false;
          if (res.ok) {{
            if (normalizeProductCode(els.singleCode.value) === code) {{
              state.singleProductName = name;
              state.singleProductSource = '오프라인 사전';
              setSingleLookupPill('오프라인 사전 적용됨');
              renderPreview();
            }}
            resetDictForm();
            showToast(`오프라인 사전에 저장되었습니다: ${{name}}`);
          }}
        }});

        els.dictBulkSaveBtn.addEventListener('click', async () => {{
          const raw = els.dictBulkInput.value;
          if (!raw.trim()) {{ showToast('등록할 바코드와 상품명을 입력해 주세요.', 'error'); return; }}
          const entries = parseBulkProductEntries(raw);
          if (entries.length === 0) {{
            showToast('바코드와 상품명이 쉼표(,) 또는 탭으로 구분된 줄이 없습니다.', 'warn');
            return;
          }}
          els.dictBulkSaveBtn.disabled = true;
          const res = await adminUpsertServerDict({{ entries }});
          els.dictBulkSaveBtn.disabled = false;
          if (res.ok) {{
            els.dictBulkInput.value = '';
            showToast(`${{res.changed}}개 상품이 오프라인 사전에 저장되었습니다.`);
          }}
        }});

        els.dictSearchInput.addEventListener('input', renderProductDictList);

        els.dictList.addEventListener('click', async (e) => {{
          const applyBtn = e.target.closest('[data-dict-apply]');
          if (applyBtn) {{
            const code = applyBtn.dataset.dictApply;
            const info = state.serverDict[code];
            if (!info) return;
            clearTimeout(singleLookupTimer);
            singleLookupSeq++;
            switchMode('single');
            if (state.singleTextIsSample) {{
              els.singleText.value = '';
              state.singleTextIsSample = false;
            }}
            els.singleCode.value = code;
            state.singleProductName = info.name;
            state.singleProductSource = '오프라인 사전';
            setSingleLookupPill('오프라인 사전 적용됨');
            singleScannerHook.syncValue();
            renderPreview();
            closeDictDrawer();
            showToast(`"${{info.name}}" 바코드를 적용했습니다.`);
            return;
          }}
          const editBtn = e.target.closest('[data-dict-edit]');
          if (editBtn) {{
            const code = editBtn.dataset.dictEdit;
            const info = state.serverDict[code];
            if (!info) return;
            state.editingDictCode = code;
            els.dictFormHeading.textContent = '상품 정보 수정';
            els.dictSaveBtn.textContent = '수정 저장';
            els.dictCancelEditBtn.classList.remove('hidden');
            els.dictCodeInput.value = code;
            els.dictNameInput.value = info.name;
            els.dictNameInput.focus();
            return;
          }}
          const delBtn = e.target.closest('[data-dict-del]');
          if (delBtn) {{
            const code = delBtn.dataset.dictDel;
            const res = await adminDeleteServerDict(code);
            if (res.ok) showToast('오프라인 상품 사전에서 삭제했습니다.');
          }}
        }});

        // Offline Dictionary export / import / restore / clear
        els.dictExportCsvBtn.addEventListener('click', () => {{
          const entries = Object.entries(state.serverDict);
          if (entries.length === 0) {{ showToast('내보낼 상품이 없습니다.', 'error'); return; }}
          const rows = [['바코드', '상품명', '출처']];
          entries.forEach(([c, info]) => {{
            rows.push([
              `"${{c.replace(/"/g, '""')}}"`,
              `"${{String(info.name || '').replace(/"/g, '""')}}"`,
              '"오프라인 사전"'
            ]);
          }});
          const csv = '\\uFEFF' + rows.map(r => r.join(',')).join('\\r\\n');
          const url = URL.createObjectURL(new Blob([csv], {{ type: 'text/csv;charset=utf-8;' }}));
          triggerDownload(url, `offline_product_dict_${{entries.length}}ea.csv`);
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          showToast('오프라인 상품 사전을 CSV로 저장했습니다.');
        }});

        els.dictExportJsonBtn.addEventListener('click', () => {{
          const entries = Object.keys(state.serverDict);
          if (entries.length === 0) {{ showToast('백업할 상품이 없습니다.', 'error'); return; }}
          const url = URL.createObjectURL(new Blob([JSON.stringify(state.serverDict, null, 2)], {{ type: 'application/json' }}));
          triggerDownload(url, `offline_product_dict_${{entries.length}}ea.json`);
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          showToast('오프라인 상품 사전 JSON 백업 파일을 저장했습니다.');
        }});

        els.dictImportInput.addEventListener('change', async (e) => {{
          const file = e.target.files && e.target.files[0];
          if (!file) return;
          try {{
            const buf = await file.arrayBuffer();
            let text;
            try {{
              text = new TextDecoder('utf-8', {{ fatal: true }}).decode(buf);
            }} catch (_e) {{
              text = new TextDecoder('euc-kr').decode(buf);
            }}
            let entries = [];
            if (file.name.toLowerCase().endsWith('.json')) {{
              const parsed = JSON.parse(text);
              if (!parsed || typeof parsed !== 'object') throw new Error('Invalid JSON');
              const sourceObj = parsed.items && typeof parsed.items === 'object' && !Array.isArray(parsed.items) ? parsed.items : parsed;
              Object.entries(sourceObj).forEach(([k, v]) => {{
                const code = normalizeProductCode(k);
                const name = typeof v === 'string' ? v.trim() : (v && typeof v.name === 'string' ? v.name.trim() : '');
                if (code && name) entries.push({{ code, name }});
              }});
            }} else {{
              entries = parseBulkProductEntries(text);
            }}
            if (entries.length === 0) {{
              showToast('유효한 상품 목록을 찾지 못했습니다.', 'warn');
            }} else {{
              const res = await adminUpsertServerDict({{ entries }});
              if (res.ok) showToast(`파일에서 ${{res.changed}}개 상품을 오프라인 사전에 반영했습니다.`);
            }}
          }} catch (_e) {{
            showToast('상품 사전 파일을 읽지 못했습니다.', 'error');
          }}
          e.target.value = '';
        }});

        if (els.dictRestoreEmbeddedBtn) {{
          els.dictRestoreEmbeddedBtn.addEventListener('click', () => {{
            state.serverDict = {{ ...state.serverDict, ...cloneEmbeddedOfflineDict() }};
            saveOfflineDict(state.serverDict);
            const curSingle = normalizeProductCode(els.singleCode.value);
            if (curSingle && !matchRule(curSingle)) {{
              const k = getKnownProduct(curSingle);
              if (k) {{ state.singleProductName = k.name; state.singleProductSource = k.source; }}
            }}
            const curDamage = normalizeProductCode(els.damageCode.value);
            if (curDamage && !matchRule(curDamage)) {{
              const k = getKnownProduct(curDamage);
              if (k) {{ state.damageProductName = k.name; state.damageProductSource = k.source; }}
            }}
            updateDictCountBadge();
            renderProductDictList();
            renderPreview();
            showToast('기본 내장 상품 {n_items}개를 복원했습니다.');
          }});
        }}

        els.dictClearAllBtn.addEventListener('click', async () => {{
          const total = Object.keys(state.serverDict).length;
          if (total === 0) return;
          if (!window.confirm(`오프라인 상품 사전 ${{total}}건을 모두 비울까요? (기본 {n_items}개는 언제든 복원할 수 있습니다)`)) return;
          const res = await adminUpsertServerDict({{ clearAll: true }});
          if (res.ok) showToast('오프라인 상품 사전을 모두 비웠습니다.');
        }});"""

    html = replace_once(html, old_init_handlers, new_init_handlers, "init-dict-handlers")

    # 20. Photo lookup & save handlers cleanup
    html = replace_once(
        html,
        """        els.photoLookupBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.photoCodeInput.value);
          if (!code) { showToast('바코드 번호를 먼저 입력해 주세요.', 'error'); return; }
          els.photoLookupBtn.textContent = '조회 중...';
          const res = await lookupProductByCode(code, { bypassCache: true });
          els.photoLookupBtn.textContent = '상품명 재조회';
          if (res.found) {
            setPhotoReadonlyProduct(res.name, res.source);
            setPhotoScanStatus(`${res.source}에서 상품명을 찾았습니다: ${res.name}`, 'ok');
          } else {
            setPhotoReadonlyProduct('', '');
            setPhotoScanStatus(
              state.apiStatus.isAdmin
                ? '등록된 상품명이 없습니다. 아래 관리자 칸에서 수동 등록할 수 있습니다.'
                : '등록된 상품명이 없습니다. 미등록 바코드 수동 등록은 관리자만 가능합니다.',
              'warn'
            );
          }
        });

        // Admin-only save inside Photo Scanner modal
        els.photoAdminSaveBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.photoCodeInput.value);
          const name = els.photoAdminNameInput.value.trim();
          if (!code || !name) { showToast('바코드 번호와 상품명을 모두 입력해 주세요.', 'error'); return; }
          els.photoAdminSaveBtn.disabled = true;
          const res = await adminUpsertServerDict({ code, name });
          els.photoAdminSaveBtn.disabled = false;
          if (res.ok) {
            setPhotoReadonlyProduct(name, '관리자 등록');
            setPhotoScanStatus(`관리자 공용 사전에 저장되었습니다 (${code} · ${name})`, 'ok');
            showToast(`공용 상품 사전에 저장되었습니다: ${name}`);
          }
        });""",
        """        els.photoLookupBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.photoCodeInput.value);
          if (!code) { showToast('바코드 번호를 먼저 입력해 주세요.', 'error'); return; }
          const res = await lookupProductByCode(code, { bypassCache: true });
          if (res.found) {
            setPhotoReadonlyProduct(res.name, res.source);
            setPhotoScanStatus(`${res.source}에서 상품명을 찾았습니다: ${res.name}`, 'ok');
          } else {
            setPhotoReadonlyProduct('', '');
            setPhotoScanStatus('오프라인 사전에 없는 상품입니다. 아래 입력칸에서 상품명을 바로 등록할 수 있습니다.', 'warn');
          }
        });

        // Offline save inside Photo Scanner modal
        els.photoAdminSaveBtn.addEventListener('click', async () => {
          const code = normalizeProductCode(els.photoCodeInput.value);
          const name = els.photoAdminNameInput.value.trim();
          if (!code || !name) { showToast('바코드 번호와 상품명을 모두 입력해 주세요.', 'error'); return; }
          els.photoAdminSaveBtn.disabled = true;
          const res = await adminUpsertServerDict({ code, name });
          els.photoAdminSaveBtn.disabled = false;
          if (res.ok) {
            setPhotoReadonlyProduct(name, '오프라인 사전');
            setPhotoScanStatus(`오프라인 사전에 저장되었습니다 (${code} · ${name})`, 'ok');
            showToast(`오프라인 사전에 저장되었습니다: ${name}`);
          }
        });""",
        "photo-lookup-and-save-handlers",
    )

    # 21. Hide #js-blocked-banner once boot succeeds, and report any boot error if one ever occurs
    html = replace_once(
        html,
        """      /* =========================================================================
       * 15. Initial Boot
       * ========================================================================= */
      syncSettingsToUI();
      initLiveClock();
      initProductDictionaryAndScanner();
      renderRecentChips();
      els.singleCode.value = '182-RCRT1-1-111';
      els.singleText.value = '대전1 A구역 토트';
      state.singleTextIsSample = true;
      singleScannerHook.syncValue();
      renderPreview();
      initBookmarkPrompt();
    })();""",
        """      /* =========================================================================
       * 15. Initial Boot
       * ========================================================================= */
      try {
        syncSettingsToUI();
        initLiveClock();
        initProductDictionaryAndScanner();
        renderRecentChips();
        els.singleCode.value = '182-RCRT1-1-111';
        els.singleText.value = '대전1 A구역 토트';
        state.singleTextIsSample = true;
        singleScannerHook.syncValue();
        renderPreview();
        initBookmarkPrompt();
        const jsBanner = document.getElementById('js-blocked-banner');
        if (jsBanner) jsBanner.style.display = 'none';
      } catch (bootErr) {
        const detailEl = document.getElementById('js-boot-error-detail');
        if (detailEl) detailEl.textContent = '오류 정보: ' + String(bootErr && bootErr.message ? bootErr.message : bootErr);
      }
    })();""",
        "boot-hide-js-banner",
    )

    # ---- Strict static audit on generated offline HTML ----
    if re.search(r"\bfetch\s*\(", html):
        raise RuntimeError("Audit failed: found fetch() call in offline HTML!")

    if "structuredClone" in html:
        raise RuntimeError("Audit failed: found structuredClone in offline HTML (breaks Chrome/Edge < 98)!")

    if re.search(r"\bcatch\s*\{", html):
        raise RuntimeError("Audit failed: found optional catch binding in offline HTML!")

    urls = re.findall(r"https?://[^\s'\"<>)]+", html)
    bad_urls = [u for u in urls if u != "http://www.w3.org/2000/svg"]
    if bad_urls:
        raise RuntimeError(f"Audit failed: unexpected external URLs in offline HTML: {bad_urls}")

    forbidden_tokens = [
        "Cloudflare",
        "dothome",
        "config.php",
        "FOOD_API_KEY",
        "ADMIN_PASSWORD",
        "OpenFoodFacts",
        "식약처",
        "관리자 로그인",
        "공용 서버",
        "공용 상품 사전",
    ]
    for tok in forbidden_tokens:
        if tok in html:
            raise RuntimeError(f"Audit failed: unexpected online-only token {tok!r} in offline HTML!")

    if html.count("<script>") != 1 or html.count("</script>") != 1:
        raise RuntimeError("Audit failed: unbalanced <script> tags!")

    return html


def main() -> int:
    parser = argparse.ArgumentParser(description="Build standalone offline HTML edition.")
    parser.add_argument("--fetch-live", action="store_true", help="Fetch latest dict from live coupang-barcode.link")
    args = parser.parse_args()

    src = SRC_HTML.read_text(encoding="utf-8")
    items = load_seeded_items(fetch_live=args.fetch_live)
    offline_html = build_offline_html(src, items)

    OFFLINE_DIR.mkdir(parents=True, exist_ok=True)
    KO_HTML.write_text(offline_html, encoding="utf-8")
    ASCII_HTML.write_text(offline_html, encoding="utf-8")

    # Build 1-click downloadable zip with Korean filename (UTF-8 flag set automatically by zipfile)
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.write(KO_HTML, arcname=KO_HTML.name)

    if BACKUP_DIR.exists():
        shutil.copy2(KO_HTML, BACKUP_DIR / KO_HTML.name)
        shutil.copy2(OUT_ZIP, BACKUP_DIR / OUT_ZIP.name)

    print(
        f"Built offline edition successfully:\n"
        f"  - Embedded products : {len(items)}\n"
        f"  - Korean HTML       : {KO_HTML} ({KO_HTML.stat().st_size:,} bytes)\n"
        f"  - ASCII HTML        : {ASCII_HTML} ({ASCII_HTML.stat().st_size:,} bytes)\n"
        f"  - Download ZIP      : {OUT_ZIP} ({OUT_ZIP.stat().st_size:,} bytes)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
