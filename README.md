# 대전1 바코드 생성기 (`dogd485.dothome.co.kr`)

물류센터 현장 업무용 **CODE128 바코드 생성기 · 상품 사전 · 사진 바코드 인식 · 토트 재고비우기 실패 기록 · 파손 바코드** 웹앱입니다.  
사내망에서도 막힘없이 접속할 수 있도록 **닷홈(`http://dogd485.dothome.co.kr`) PHP 호스팅**을 기본 운영 환경으로 지원하며, Cloudflare Workers와도 호환됩니다.

- **기본 운영 주소 (사내 접속 가능):** http://dogd485.dothome.co.kr
- **보조/기존 주소:** https://coupang-barcode.link

## 주요 기능 (`v3.7`)

- **단일 생성:** 바코드 즉시 생성, 1~50매 복사 인쇄, 최근 이력 자동 저장, 미리보기 상단 빠른 인쇄 버튼
- **여러 개 생성:** 상품 바코드 일괄 생성, 토트+상품 혼합 입력, 엑셀 붙여넣기/CSV·TXT 드래그 앤 드롭, `토트 + 상품 나눠 입력` 모드, 상품 사전 기반 상품명 자동 채우기
- **재고비우기 실패 기록:** 실패 토트 바코드를 스캔 즉시 등록·중복 차단·처리 상태 관리·원클릭 복사/CSV/TXT 내보내기
- **파손 탭 (`v3.6`):** 파손 사유(**리빈낙하 / 집품파손 / 포장파손**) 선택 + 바코드 생성·출력 + 사진 스캔·상품명 자동 조회
- **상단 실시간 초시계:** 현재 시각(`오후 2:25:08` / 클릭 시 24시간 전환)을 상단 헤더에 실시간 표시
- **상품 사전 · 자동 상품명 조회:**
  - 상품 바코드 입력 시 **① 관리자 공용 사전 → ② 식약처 공공 API(`C005`/`I2570`) → ③ OpenFoodFacts** 순서로 상품명 자동 조회
  - 인식된 상품명은 **수정 불가(읽기 전용)**이며 `추가 텍스트` 칸에 섞이지 않고 **바코드 라벨에 직접 적용**
  - 미등록 바코드 수동 등록·수정·삭제는 **관리자 비밀번호(`ADMIN_PASSWORD`)로 로그인한 관리자만 가능**하며 등록 즉시 모든 사용자에게 공유
- **사진 · 카메라 바코드 인식:** 쿠팡 상세페이지 캡처 업로드, 카메라 촬영, PC `Ctrl+V` 붙여넣기, 드래그 영역 확대 스캔
- **1장 인쇄 보장 (`v3.6.1`):** PC 운송장 프린터·A4·안드로이드 인쇄 스풀러 모두에서 빈 2페이지 없이 정확히 1장씩 출력

## 폴더 구조

```text
.
├── dothome-site/               # 닷홈(dogd485.dothome.co.kr) /html 업로드용 완전판 패키지
│   ├── index.html              # 바코드 생성기 메인 앱 (v3.7, PHP API 자동 연동)
│   ├── api.php                 # PHP 7.4/8.x 백엔드 (관리자 인증, 공용 사전, 식약처/OpenFoodFacts 조회)
│   ├── config.php              # FOOD_API_KEY, ADMIN_PASSWORD 설정 (직접 접속 시 403 차단)
│   ├── .htaccess               # 보안 차단 + /api/* 라우팅 + HTML 캐시 방지
│   └── data/
│       ├── product_dict.php    # 공용 상품 사전 저장 파일 (기존 25개 상품 포함, 직접 접속 시 403 차단)
│       ├── .htaccess           # data 폴더 직접 접근 차단
│       └── index.php           # 디렉터리 노출 차단
├── wrangler.jsonc              # Cloudflare Workers 설정
├── src/worker.js               # Cloudflare Worker API 백엔드
└── public/                     # Cloudflare 정적 배포 폴더
```

## 닷홈(`dogd485.dothome.co.kr`) 업로드 · 설정 방법

1. `dothome-site/` 폴더(또는 GitHub Releases의 `dothome-site.zip`)를 다운로드하여 압축을 풉니다.
2. `config.php` 파일을 메모장으로 열어 아래 2줄을 본인 값으로 채우고 저장합니다.
   - `'FOOD_API_KEY'`: 식품안전나라 OpenAPI 무료 인증키
   - `'ADMIN_PASSWORD'`: 관리자 로그인용 비밀번호
3. 닷홈 FTP(FileZilla / 알드라이브 등)로 접속해 `/html` 폴더 안에 아래 파일·폴더를 모두 덮어쓰기 업로드합니다.
   - `index.html`, `api.php`, `config.php`, `.htaccess`, `data/` 폴더 전체
4. `http://dogd485.dothome.co.kr` 에 접속해 상단 **`v3.7`** 및 `상품 사전(25)` 표시를 확인합니다.
   - 만약 닷홈 서버에서 식약처 자동 조회가 방화벽으로 막힐 경우, 닷홈 1:1 문의에 *"외부 API(`openapi.foodsafetykorea.go.kr`) 아웃바운드 방화벽 해제 요청"*을 남기면 해결됩니다. (관리자 공용 사전과 OpenFoodFacts는 즉시 동작합니다.)
   - 이후 기능 업데이트로 `index.html`만 바꿀 때는 기존 `config.php`와 `data/product_dict.php`는 덮어쓰지 않고 그대로 유지하면 등록된 상품이 보존됩니다.
