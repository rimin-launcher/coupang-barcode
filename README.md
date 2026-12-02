# 대전1 바코드 생성기 (`coupang-barcode.link`)

물류센터 현장 업무용 **CODE128 바코드 생성기 & 토트 재고비우기 실패 기록** 단일 웹앱입니다.  
외부 라이브러리/CDN 의존성 없는 순수 HTML 단일 파일로 구성되어 있으며, Cloudflare Workers Static Assets로 자동 배포할 수 있습니다.

- **운영 주소:** https://coupang-barcode.link

## 주요 기능

- **단일 생성:** 바코드 즉시 생성, 1~50매 복사 인쇄, 최근 이력 자동 저장
- **여러 개 생성:** 상품 바코드 일괄 생성, 토트+상품 혼합 입력, 엑셀 붙여넣기/CSV·TXT 드래그 앤 드롭, `토트 + 상품 나눠 입력` 모드
- **연번 생성:** 접두어/접미어/자릿수 패딩/증분 설정으로 최대 500건 자동 생성
- **재고비우기 실패 기록:** 메모장 대신 실패 토트 바코드를 스캔 즉시 등록·중복 차단·처리 상태 관리·원클릭 복사/CSV/TXT 내보내기
- **스캐너 자동 엔터 처리:** 엔터(Enter) 접미사가 없는 바코드 스캐너로 스캔해도 자동으로 입력/줄바꿈 완료
- **운송장 프린터 자동 맞춤 인쇄:** 용지 크기(mm)를 몰라도 프린터에 설정된 운송장 용지 1장에 딱 맞게 인쇄 (2장 출력 버그 해결)
- **북마크 저장 안내:** 기존 도메인에서 자동 연결 시 우측 상단에 `북마크에 저장하시겠습니까?` 안내 표시

## 폴더 구조

```text
.
├── wrangler.jsonc              # Cloudflare Workers Static Assets 배포 설정
├── public/                     # Cloudflare에 실제 배포되는 사이트 폴더
│   ├── index.html              # 바코드 생성기 메인 앱 (단일 파일)
│   └── _headers                # 보안 및 캐시 HTTP 헤더 설정
└── dothome-redirect/           # 기존 dogd485.dothome.co.kr 자동 이동용 파일
    ├── index.html              # 접속 시 https://coupang-barcode.link 로 즉시 이동
    └── .htaccess               # (선택) Apache 301 영구 리다이렉트 설정
```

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
