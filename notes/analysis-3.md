# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

이 문서는 수정 뒤에 썼다. 경로 B(오픈 소스 스킬)에서는 분석을 `harness/CONTRACT-3.md` 「문제 기록」에만 적고 이 파일을 만들지 않았기 때문이다. 근거는 고치기 전 코드(`oss-3` 태그)와 수정 커밋(`df7750e`)의 diff다. 줄 번호는 `oss-3` 기준이다.

## 1. 왜 받아지나 (원인)

요청 `/reservations/new/` → `reservations/views.py:reservation_new`. 규칙 판단은 이 뷰의 `if / elif` 사슬 한 곳에 있고, 확인하는 순서가 곧 안내 문구의 우선순위다. 서로 다른 결함 두 개가 이 사슬 안에 있다.

| | 결함 | 코드 | 결과 |
|---|---|---|---|
| 1 | 휴무 요일 기준이 어긋난다 | `reservations/views.py:51` `int(pickup_date.strftime("%w")) == setting.closed_weekday` | `%w`는 일요일=0 · 월요일=1이고, 매장 설정 `closed_weekday`는 월요일=0이다(`reservations/models.py:14` 「0=월 ... 6=일」). 그래서 월요일(휴무)은 받아지고 일요일은 「월요일 휴무」로 거절된다 |
| 2 | 하루 한도의 합계가 그날이 아니라 같은 「시각」만 더한다 | `reservations/views.py:65-67` `filter(store=store, product=product, pickup_at=pickup_at)` | 시각이 다르면 같은 날이어도 세지 않는다. 한도 12개인 날 11:00에 10개가 있어도 12:00에 3개가 받아져 합계 13개가 된다. 시각을 바꿔 가며 예약하면 한도를 훨씬 넘길 수 있다 |

- 결함 1은 `weekday()`(월요일=0)와 `strftime("%w")`(일요일=0)의 기준 차이다. 같은 숫자 비교가 하루 어긋난다.
- 결함 2는 업무 규칙(`docs/rules-3.md` RP6)의 「하루 한도」를 코드가 「같은 시각 한도」로 구현한 것이다. 「예약 현황」 표(`reservations/status.py`)는 그날 합계를 서울 시각 날짜로 세므로, 표와 접수 판단의 기준도 어긋난다.

## 2. 어떻게 고칠까 — 방법 두 가지

| | 방법 A. 뷰의 판단 조건 두 줄만 규칙에 맞춘다 | 방법 B. 데이터 쪽을 맞춘다 |
|---|---|---|
| 내용 | (1) `pickup_date.weekday() == setting.closed_weekday`로 비교한다. (2) 합계를 `pickup_at__date=pickup_date`(서울 시각 날짜)로 센다 | (1) 매장 설정의 `closed_weekday` 값을 `%w` 기준으로 바꾼다. (2) 예약에 날짜 열을 더해 그 열로 센다 |
| 바꾸는 파일 | `reservations/views.py` | `reservations/models.py` · 마이그레이션 · `reservations/seeding.py` · 화면 문구 · `reservations/status.py` |
| 데이터 | 그대로 | 저장된 설정과 예약을 바꿔야 한다 |
| 제약 | 안내 문구 · 우선순위 · 저장 · 알림이 그대로다(제약 1 · 2 · 3) | seed는 고치지 않는다(「폴더」 표). 설정의 의미(0=월)도 모델 설명과 달라진다 |
| 위험 | 서울 시각 날짜를 쓰지 않으면 UTC로 저장된 예약의 날짜가 어긋난다 → 현재 시간대로 날짜를 계산한다 | 범위가 넓고 `status.py`까지 닿는다 |

**추천: 방법 A.** 원인이 판단 조건 두 곳이라 그 두 줄만 고치면 된다. 모델 · 데이터 · seed · 현황 표는 건드리지 않는다. 요일은 어느 매장 · 어느 휴무 요일에도, 합계는 어느 한도에도 맞는 일반 식이다.

## 3. 어디까지 영향이 가나

바꿀 코드는 `reservation_new` 안의 두 조건이다(`git grep`: `closed_weekday` · `strftime("%w")` · `pickup_at=`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `views.py:51` 휴무 요일 비교 | `reservation_new` 안에서만 | 픽업 예약 접수의 휴무 요일 안내(C1) |
| `views.py:65-67` 하루 한도 합계 | `reservation_new` 안에서만 | 픽업 예약 접수의 「남은 수량」 안내(RP6 · C2) |

- `closed_weekday`는 `reservations/models.py:14` · `seeding.py:34, 43` · `views.py:51-52`에서 쓴다. 이 중 바꾸는 것은 `views.py:51`의 비교뿐이고, 안내 문구(`views.py:52`)는 그대로다.
- 판단 사슬의 순서(수량 → 날짜 → 휴무 → 영업시간 → 2시간 → 한도)를 바꾸지 않는다. 우선순위(PRIO)와 다른 규칙(RP2~RP5)의 결과가 같아야 한다.
- 「예약 현황」 표(`reservations/status.py`)는 저장된 예약을 읽기만 하므로 바뀌지 않는다.

## 4. 범위

- **바꿀 파일:** `reservations/views.py`
- **건드리지 않을 파일:** `reservations/models.py` · `reservations/status.py` · `reservations/seeding.py` · `bakery/settings.py` · `templates/reservations/` · `catalog/` · `harness/` · `docs/` · 테스트
- **고친 코드가 닿는 화면:** 픽업 예약 접수(`/reservations/new/`)의 결과 안내
- **영향 요약:** 파일 1개를 바꾸면 픽업 예약 접수의 휴무 요일 판단과 하루 한도 합계가 영향을 받는다.

## 5. 지킬 기능 후보

`harness/CONTRACT-3.md` 「지킬 기능」 표와 같다. 같은 판단 사슬 안의 다른 규칙이 이번 수정으로 깨지지 않아야 한다.

| 번호 | 기능 |
|---|---|
| OK | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 |
| RP2 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 |
| RP3 | 픽업은 지금부터 2시간 뒤부터 받는다 |
| RP4 | 픽업 날짜는 오늘부터 7일 이내만 받는다 |
| RP5 | 한 번에 1~10개만 받는다 |
| RP6 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 |
| PRIO | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 |
