<?php
/**
 * 대전1 바코드 생성기 — 닷홈(dogd485.dothome.co.kr) 서버 설정 파일
 *
 * [설정 방법]
 * 아래 두 값에 본인의 키와 비밀번호를 입력한 뒤 닷홈 FTP의 /html/config.php 로 업로드하세요.
 * (웹 브라우저에서 /config.php 주소로 직접 접속해도 403 차단되므로 외부에 노출되지 않습니다.)
 */
if (basename(__FILE__) === basename(isset($_SERVER['SCRIPT_FILENAME']) ? $_SERVER['SCRIPT_FILENAME'] : '')) {
    http_response_code(403);
    exit;
}

return array(
    // 1) 식품안전나라 OpenAPI 무료 인증키 (https://www.foodsafetykorea.go.kr — C005 / I2570)
    'FOOD_API_KEY' => '여기에_식약처_인증키_입력',

    // 2) 관리자 전용 비밀번호 (미등록 바코드 수동 등록·수정·삭제 권한)
    'ADMIN_PASSWORD' => '여기에_관리자_비밀번호_입력',
);
