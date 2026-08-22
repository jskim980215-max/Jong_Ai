/**
 * GAS 유틸 — 국토부 XML 파싱(정제) + 백엔드 관리자 토큰 발급.
 * 값이 없으면 임의로 만들지 않는다(빈 값/스킵).
 */

/** 국토부 아파트 매매 XML → 표준 실거래 dict 배열 (거래금액 만원→원). */
function parseMolitXml_(xmlText, lawd) {
  var out = [];
  var doc, root;
  try {
    doc = XmlService.parse(xmlText);
    root = doc.getRootElement();
  } catch (e) {
    Logger.log('XML 파싱 실패(' + lawd + '): ' + e);
    return out;
  }
  // 오류 헤더 확인
  var codeEl = getDescendant_(root, 'resultCode') || getDescendant_(root, 'returnReasonCode');
  if (codeEl) {
    var code = codeEl.getText();
    if (code !== '00' && code !== '000') {
      Logger.log('MOLIT 오류코드(' + lawd + '): ' + code);
      return out;
    }
  }
  var items = getAllDescendants_(root, 'item');
  items.forEach(function (item) {
    var amount = t_(item, ['dealAmount', '거래금액']);
    var price = null;
    if (amount) {
      var digits = amount.replace(/[,\s]/g, '');
      if (/^\d+$/.test(digits)) price = parseInt(digits, 10) * 10000; // 만원→원
    }
    var y = t_(item, ['dealYear', '년']), m = t_(item, ['dealMonth', '월']), d = t_(item, ['dealDay', '일']);
    var dealDate = (y && m && d) ? (y + '-' + pad_(m) + '-' + pad_(d)) : null;
    var area = t_(item, ['excluUseAr', '전용면적']);
    var canceled = (t_(item, ['cdealType', '해제여부']) || '').toUpperCase();
    if (price === null && dealDate === null) return; // 무의미 → 스킵(임의생성 안 함)

    out.push({
      sigungu: t_(item, ['sggCd', '지역코드']) || lawd,
      legal_dong_code: lawd,                       // 앞5자리(요청 기준)
      legal_dong: t_(item, ['umdNm', '법정동']),
      road_name: t_(item, ['roadNm', '도로명']),
      building_name: t_(item, ['aptNm', '아파트', '단지명']),
      building_number: t_(item, ['jibun', '지번']),
      property_type: '아파트',
      exclusive_area: area ? parseFloat(area) : null,
      floor: t_(item, ['floor', '층']),
      build_year: parseIntOrNull_(t_(item, ['buildYear', '건축년도'])),
      deal_price: price,
      deal_date: dealDate,
      deal_type: t_(item, ['dealingGbn', '거래유형']),
      canceled: (canceled === 'O' || canceled === 'Y'),
      source: 'MOLIT',
      source_url: 'https://www.data.go.kr/data/15126468/openapi.do'
    });
  });
  return out;
}

/** 백엔드 관리자 토큰 (OAuth2 password 폼). */
function getAdminToken_(backend, props) {
  var res = UrlFetchApp.fetch(backend + '/api/auth/login', {
    method: 'post', muteHttpExceptions: true,
    payload: { username: props.getProperty('ADMIN_EMAIL'), password: props.getProperty('ADMIN_PW') }
  });
  return JSON.parse(res.getContentText()).access_token;
}

// ---- XML 헬퍼 ----
function t_(el, names) {
  for (var i = 0; i < names.length; i++) {
    var c = el.getChild(names[i]);
    if (c && c.getText() && c.getText().trim()) return c.getText().trim();
  }
  return null;
}
function pad_(s) { s = String(s); return s.length < 2 ? '0' + s : s; }
function parseIntOrNull_(s) { return (s && /^\d+$/.test(s)) ? parseInt(s, 10) : null; }
function getDescendant_(root, name) {
  var found = null;
  (function walk(e) {
    if (found) return;
    if (e.getName && e.getName() === name) { found = e; return; }
    (e.getChildren ? e.getChildren() : []).forEach(walk);
  })(root);
  return found;
}
function getAllDescendants_(root, name) {
  var acc = [];
  (function walk(e) {
    if (e.getName && e.getName() === name) acc.push(e);
    (e.getChildren ? e.getChildren() : []).forEach(walk);
  })(root);
  return acc;
}
