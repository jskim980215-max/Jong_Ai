/**
 * GAS 수집기 — 국토부 아파트 매매 실거래가(공식·무료 API)를 받아
 * 정제 후 백엔드 /api/admin/transactions/bulk 로 배치 전송한다.
 *
 * 사용자 웹 요청과 분리된 "시간 트리거" 배치. 크롤링 아님(공식 API만 호출).
 *
 * [설정] 스크립트 속성(파일 > 프로젝트 속성 > 스크립트 속성)에 저장:
 *   MOLIT_KEY   : 공공데이터포털 서비스키(디코딩 키)
 *   BACKEND     : 예) https://auction-backend-kmbh.onrender.com
 *   ADMIN_EMAIL : 관리자 이메일 (백엔드 로그인)
 *   ADMIN_PW    : 관리자 비밀번호
 *   LAWD_LIST   : 수집할 법정동코드 앞5자리 CSV. 예) 11680,27260,41287
 *
 * [트리거] 시간 기반 트리거로 collectMolit 를 하루 1회 실행(권장).
 * [한도] GAS 실행시간/UrlFetch 한도가 있으므로 지역 수를 배치로 조절.
 *   공식 한도: https://developers.google.com/apps-script/guides/services/quotas (확인 필요)
 */
var BASE = 'https://apis.data.go.kr/1613000';
var APT_TRADE = '/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade';

function collectMolit() {
  var props = PropertiesService.getScriptProperties();
  var key = props.getProperty('MOLIT_KEY');
  var backend = props.getProperty('BACKEND');
  var lawds = (props.getProperty('LAWD_LIST') || '').split(',').map(function (s) { return s.trim(); }).filter(String);
  if (!key || !backend || !lawds.length) {
    Logger.log('설정 누락: MOLIT_KEY/BACKEND/LAWD_LIST 를 스크립트 속성에 넣으세요.');
    return;
  }
  var ymd = Utilities.formatDate(new Date(), 'Asia/Seoul', 'yyyyMM');
  var token = getAdminToken_(backend, props);
  var totalSent = 0;

  lawds.forEach(function (lawd) {
    try {
      var url = BASE + APT_TRADE + '?serviceKey=' + encodeURIComponent(key)
              + '&LAWD_CD=' + lawd + '&DEAL_YMD=' + ymd + '&numOfRows=1000&pageNo=1';
      var xml = UrlFetchApp.fetch(url, { muteHttpExceptions: true }).getContentText();
      var items = parseMolitXml_(xml, lawd);
      if (!items.length) return;
      // 백엔드로 배치 전송 (캐시 테이블에 dedup upsert)
      var res = UrlFetchApp.fetch(backend + '/api/admin/transactions/bulk', {
        method: 'post', contentType: 'application/json',
        headers: { Authorization: 'Bearer ' + token },
        muteHttpExceptions: true,
        payload: JSON.stringify({ source: 'MOLIT_GAS', kind: 'molit_apt_trade',
                                  note: lawd + ' ' + ymd, items: items })
      });
      Logger.log(lawd + ': ' + res.getContentText());
      totalSent += items.length;
      Utilities.sleep(300); // 예의상 간격
    } catch (e) {
      Logger.log('오류(' + lawd + '): ' + e);
    }
  });
  Logger.log('총 전송 실거래: ' + totalSent);
}
