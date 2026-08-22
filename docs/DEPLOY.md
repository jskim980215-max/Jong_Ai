# 배포 가이드 — 진짜 접속 URL 만들기 (Render)

Render 한 곳에서 **백엔드 + 프론트 + 데이터베이스**를 한 번에 올립니다.
`render.yaml`(블루프린트)이 이미 repo에 있어서, 아래처럼 클릭만 하면 됩니다.

## 준비물
- Render 계정 (무료) — https://render.com (GitHub 계정으로 가입 가능)
- 이 GitHub repo 접근 권한

## 클릭 순서 (약 5분 + 빌드 대기)
1. https://render.com 로그인 → **New +** → **Blueprint**
2. **Connect a repository** → 이 repo(`Jong_Ai`) 선택
3. Render가 `render.yaml`을 자동 인식 → 서비스 3개가 보임
   - `auction-backend` (백엔드)
   - `auction-frontend` (프론트)
   - `auction-db` (PostgreSQL)
4. **Apply** 클릭 → 자동으로 빌드·배포 시작 (몇 분 소요)
5. 완료되면 각 서비스에 URL이 생김:
   - 프론트: `https://auction-frontend-xxxx.onrender.com` ← **이게 접속 주소!**
   - 백엔드: `https://auction-backend-xxxx.onrender.com/docs` (API 문서)

## 배포 후 딱 하나 (지도 뜨게)
카카오 지도는 **접속 도메인 등록**이 필요합니다.
1. https://developers.kakao.com → 내 앱(경매분석) → **앱 → 일반 → 플랫폼(Web)**
2. 사이트 도메인에 프론트 URL 추가 → 저장
   ```
   https://auction-frontend-xxxx.onrender.com
   ```
3. 페이지 새로고침 → 지도 마커 표시됨

## 데모 로그인 (일일 리포트)
- 이메일: `admin@example.com` / 비밀번호: `admin1234`
- (배포 시 자동 생성됨. 운영 전환 시 반드시 비밀번호/SECRET_KEY 변경)

## 참고
- Render 무료 플랜은 15분 미사용 시 슬립 → 첫 접속이 느릴 수 있음(정상).
- 실거래가(MOLIT) 키·참조월은 `backend/.env`에 포함되어 자동 적용됨.
- 데이터는 현재 **샘플(경매) + 실거래(국토부)** 조합. 실제 경매물건은 외부 승인 후 연결.
- 운영 체크리스트: `SECRET_KEY` 교체, CORS 도메인 제한(`app/main.py`), 키 재발급 여부.
