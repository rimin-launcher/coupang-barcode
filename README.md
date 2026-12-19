# 대전1 바코드 생성기 (`coupang-barcode.link` · 오프라인 단독판)

물류센터 현장 업무용 **CODE128 바코드 생성기 · 상품 사전 · 사진 바코드 인식 · 토트 재고비우기 실패 기록 · 파손 바코드** 앱입니다.  
온라인 웹 버전(`https://coupang-barcode.link`)과 **인터넷 없이 단독 실행되는 100% 오프라인 단일 HTML 파일**을 함께 제공합니다.

- **온라인 주소:** https://coupang-barcode.link
- **오프라인 단독판 1클릭 다운로드:** [`barcode-generator-offline.zip`](https://github.com/rimin-launcher/coupang-barcode/raw/main/barcode-generator-offline.zip)

## 오프라인 단독 실행 방법 (인터넷 불필요)

1. [`barcode-generator-offline.zip`](https://github.com/rimin-launcher/coupang-barcode/raw/main/barcode-generator-offline.zip)을 내려받아 압축을 풉니다.
2. 압축을 푼 폴더의 **`대전1_바코드생성기_오프라인.html`** 파일을 더블클릭해 브라우저(Chrome·Edge 등)로 엽니다.
3. 인터넷이 완전히 끊긴 PC·모바일·USB에서도 바로 실행됩니다.
   - 현재 등록된 **25개 상품이 파일 안에 기본 내장**되어 있습니다.
   - 추가·수정한 상품은 해당 브라우저에 자동 저장되며, 다른 PC로 옮길 때는 **상품 사전 → JSON 백업 / 불러오기**를 사용합니다.
   - 전체 비우기를 했더라도 **기본 25개 복원** 버튼으로 언제든 내장 상품을 되살릴 수 있습니다.

### 오프라인 파일 다시 빌드하기

```bash
python3 scripts/build_offline.py            # 로컬 시드(dothome-site/data/product_dict.php) 기준 빌드
python3 scripts/build_offline.py --fetch-live  # coupang-barcode.link 최신 공용 사전 반영 빌드
```

## 주요 기능 (`v3.7`)

- **단일 생성:** 바코드 즉시 생성, 1~50매 복사 인쇄, 최근 이력 자동 저장, 미리보기 상단 빠른 인쇄 버튼
- **여러 개 생성:** 상품 바코드 일괄 생성, 토트+상품 혼합 입력, 엑셀 붙여넣기/CSV·TXT 드래그 앤 드롭, `토트 + 상품 나눠 입력` 모드, 상품 사전 기반 상품명 자동 채우기
- **재고비우기 실패 기록:** 실패 토트 바코드를 스캔 즉시 등록·중복 차단·처리 상태 관리·원클릭 복사/CSV/TXT 내보내기
- **파손 탭 (`v3.6`):** 파손 사유(**리빈낙하 / 집품파손 / 포장파손**) 선택 + 바코드 생성·출력 + 사진 스캔·상품명 자동 조회
- **상단 실시간 초시계:** 현재 시각(`오후 2:25:08` / 클릭 시 24시간 전환)을 상단 헤더에 실시간 표시
- **상품 사전 · 자동 상품명 조회:**
  - 온라인: **① 관리자 공용 사전 → ② 식약처 공공 API(`C005`/`I2570`) → ③ OpenFoodFacts** 순서로 자동 조회
  - 오프라인 단독판: **기본 25개 내장 상품 + 브라우저 로컬 사전(추가·수정·삭제·CSV/JSON 백업·복원)**으로 100% 오프라인 동작
  - 인식된 상품명은 **수정 불가(읽기 전용)**이며 `추가 텍스트` 칸에 섞이지 않고 **바코드 라벨에 직접 적용**
- **사진 · 카메라 바코드 인식:** 쿠팡 상세페이지 캡처 업로드, 카메라 촬영, PC `Ctrl+V` 붙여넣기, 드래그 영역 확대 스캔 (100% 브라우저 내부 오프라인 디코딩)
- **1장 인쇄 보장 (`v3.6.1`):** PC 운송장 프린터·A4·안드로이드 인쇄 스풀러 모두에서 빈 2페이지 없이 정확히 1장씩 출력

## 폴더 구조

```text
.
├── public/index.html                    # 온라인 배포용 메인 앱 (Cloudflare Workers)
├── src/worker.js                        # Cloudflare Worker API 백엔드
├── wrangler.jsonc                       # Cloudflare Workers 설정
├── scripts/build_offline.py             # 100% 오프라인 단독 HTML + ZIP 자동 생성 스크립트
├── offline/
│   ├── 대전1_바코드생성기_오프라인.html  # 오프라인 단독 실행 HTML (25개 상품 내장)
│   └── barcode-generator-offline.html   # 영문 파일명 동일본
├── barcode-generator-offline.zip        # 1클릭 다운로드용 오프라인 ZIP
├── dothome-redirect/                    # dogd485.dothome.co.kr → https://coupang-barcode.link 리다이렉트
└── dothome-site/                        # 닷홈 PHP 자체 호스팅 패키지 (백업/참고용)
```
