# 대전1 바코드 생성기 (`coupang-barcode.link`)

물류센터 현장 업무용 **CODE128 바코드 생성기 · 상품 사전 · 사진 바코드 인식 · 토트 재고비우기 실패 기록** 웹앱입니다.  
Cloudflare Workers(Static Assets + `/api/*` 상품명 조회 API)로 자동 배포됩니다.

- **운영 주소:** https://coupang-barcode.link

## 주요 기능

- **단일 생성:** 바코드 즉시 생성, 1~50매 복사 인쇄, 최근 이력 자동 저장, 미리보기 상단 빠른 인쇄 버튼
- **여러 개 생성:** 상품 바코드 일괄 생성, 토트+상품 혼합 입력, 엑셀 붙여넣기/CSV·TXT 드래그 앤 드롭, `토트 + 상품 나눠 입력` 모드, 상품 사전 기반 상품명 자동 채우기
- **상품 사전 · 자동 상품명 조회 (`v3.5`):**
  - 숫자 상품 바코드(EAN-13/EAN-8/UPC) 입력 시 **① 관리자 공용 사전(Cloudflare KV) → ② 식약처 공공 API(`C005`/`I2570`) → ③ OpenFoodFacts** 순서로 상품명 자동 조회
  - 인식된 상품명은 **수정 불가(읽기 전용)**이며 `추가 텍스트` 칸에 섞이지 않고 **바코드 라벨에 직접 적용** (`추가 텍스트`는 구역·메모 등 별도 문구 전용)
  - 인식되지 않는 바코드의 수동 등록·수정·삭제는 **관리자 비밀번호(`ADMIN_PASSWORD`)로 로그인한 관리자만 가능**하며, 등록 시 모든 사용자에게 자동 공유
- **사진 · 카메라 바코드 인식 (`v3.5`):**
  - 쿠팡 상세페이지 캡처 사진 업로드, 스마트폰 카메라 촬영, PC `Ctrl+V` 클립보드 붙여넣기 지원
  - 긴 캡처 사진에서도 바코드 영역만 손가락/마우스로 드래그해 확대 재인식 가능 (일반 사용자는 상품명 읽기 전용, 관리자 로그인 시 수동 등록 가능)
- **재고비우기 실패 기록:** 메모장 대신 실패 토트 바코드를 스캔 즉시 등록·중복 차단·처리 상태 관리·원클릭 복사/CSV/TXT 내보내기
- **스캐너 자동 엔터 처리:** 엔터(Enter) 접미사가 없는 바코드 스캐너로 스캔해도 자동으로 입력/줄바꿈 완료
- **운송장 프린터 자동 맞춤 인쇄:** `프린터 자동 인식 (기본)` 단일 모드로 용지 크기(mm)를 몰라도 프린터에 설정된 운송장 용지 1장에 딱 맞게 인쇄
- **북마크 저장 안내:** 기존 도메인에서 자동 연결 시 우측 상단에 `북마크에 저장하시겠습니까?` 안내 표시

## 폴더 구조

```text
.
├── wrangler.jsonc              # Cloudflare Workers (Static Assets + /api/* Worker + PRODUCT_DICT KV)
├── src/
│   └── worker.js               # /api/status, /api/lookup, /api/dict, /api/admin/login|logout
├── public/                     # Cloudflare에 실제 배포되는 정적 사이트 폴더
│   ├── index.html              # 바코드 생성기 메인 앱 (단일 파일)
│   └── _headers                # 보안 및 캐시 HTTP 헤더 설정
└── dothome-redirect/           # 기존 dogd485.dothome.co.kr 자동 이동용 파일
    ├── index.html              # 접속 시 https://coupang-barcode.link 로 즉시 이동
    └── .htaccess               # (선택) Apache 301 영구 리다이렉트 설정
```

## Cloudflare 시크릿 설정 (`FOOD_API_KEY`, `ADMIN_PASSWORD`)

Cloudflare 대시보드 → **Workers & Pages** → **`coupang-barcode`** → **Settings** → **Variables and Secrets** → **+ Add** 에서 아래 2개 Secret을 등록합니다.

1. **`FOOD_API_KEY`** *(선택 · 식약처 국내 식품 DB)*
   - [식품안전나라 OpenAPI](https://www.foodsafetykorea.go.kr/apiMain.do) 무료 인증키 (`C005` 바코드연계제품정보, `I2570` 유통바코드)
2. **`ADMIN_PASSWORD`** *(관리자 전용 수동 등록 비밀번호)*
   - Type: `Secret`, Variable name: `ADMIN_PASSWORD`, Value: 본인만 아는 관리자 비밀번호
   - 공용 상품 사전 저장소(`PRODUCT_DICT` Cloudflare KV)는 `wrangler.jsonc`를 통해 배포 시 자동 생성·연결됩니다.

## Cloudflare 배포 방법 (Git 연동)

1. Cloudflare 대시보드 → **Workers & Pages** → **+ Create application** → **From Git repository** 선택
2. GitHub 저장소 `rimin-launcher/coupang-barcode` 선택
3. 빌드 설정은 그대로 유지:
   - **Build command:** 비워둠
   - **Deploy command:** `npx wrangler deploy` (기본값)
4. **Save and Deploy** 클릭
5. 배포 완료 후 프로젝트 화면의 **Domains** → **Add a custom domain +** 에서 `coupang-barcode.link` 추가

## 기존 닷홈(`dogd485.dothome.co.kr`) 자동 연결 방법

`dothome-redirect/index.html` 파일을 기존 닷홈 FTP의 `/html/index.html`에 덮어쓰기하면,  
기존 주소로 접속하는 사용자가 자동으로 `https://coupang-barcode.link`로 이동하며 우측 상단에 북마크 저장 안내가 표시됩니다.
