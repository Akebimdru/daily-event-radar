# 🌅 아침 7시 줍줍 레이더 (Daily Event Radar)

자취생 식비·생활비 절약을 위해 **매일 아침 7시(KST)** 기준으로 **전날 오전 07:00 ~ 당일 오전 06:59** 사이에 올라온 단순 참여 이벤트(기프티콘·상품권·현금·공공기관 설문/퀴즈)만 자동으로 수집·선별해 보여주는 정적 웹 대시보드입니다.

## 주요 기능

- **정확한 24시간 수집 구간**: 전날 `07:00:00` ~ 당일 `06:59:59 KST` 공고를 밀리초 단위 게시 시각 기준으로 분류합니다. (낮에 실행 시 `07시 이후 추가` 탭도 별도 제공)
- **이름·전화번호 수준 단순 참여 선별**:
  - 구글폼 / 네이버폼 / 모아폼 등 직접 응모 링크 자동 추출
  - `무로그인`, `1분 설문`, `퀴즈`, `공공기관/지자체` 이벤트 가산점
  - 구매인증·영수증·초대코드·계좌개설·카드발급·당첨자 발표·체험단 등 자동 제외
- **1초 복사 도우미 (완전 로컬 저장)**:
  - 이름, 전화번호(`010-xxxx-xxxx` / 숫자만), 이메일, 자주 쓰는 소감 문구를 브라우저 `localStorage`에만 보관 (외부 서버 전송 없음)
  - 응모 버튼 클릭 시 전화번호 자동 복사 옵션 + 응모 완료 체크 / 즐겨찾기 / 숨기기 지원
- **이중 자동 업데이트**:
  - **Orca 자동화**: 매일 오전 7시(KST) 자동 실행 + PC/Orca가 꺼져 있었더라도 켜는 즉시 밀린 실행 자동 처리 (`missed-run-grace-minutes`)
  - **GitHub Actions 백업 스케줄**: PC를 켜지 않는 날에도 매일 오전 7시(KST) GitHub Pages 자동 갱신

## 로컬 실행 방법

```powershell
# 1. 최신 이벤트 수집
python scripts/collect_events.py --output-dir docs/data --max-posts 180

# 2. 로컬 미리보기 서버 실행
python -m http.server 8765 --directory docs
```

브라우저에서 `http://localhost:8765` 로 접속하면 됩니다.

## 수동 업데이트 & GitHub Pages 배포

```powershell
powershell -ExecutionPolicy Bypass -File scripts/update_and_publish.ps1
```
