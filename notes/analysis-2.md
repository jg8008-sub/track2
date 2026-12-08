# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

이 문서는 수정 뒤에 썼다. 경로 B(오픈 소스 스킬)에서는 분석을 `harness/CONTRACT-2.md` 「문제 기록」에만 적고 이 파일을 만들지 않았기 때문이다. 근거는 고치기 전 코드(`oss-2` 태그)와 수정 커밋(`b83820d`)의 diff다. 줄 번호는 `oss-2` 기준이다.

## 1. 왜 다른가 (원인)

골드 회원가를 계산하는 곳이 화면마다 따로 있고, 할인율 설정(`MEMBER_DISCOUNT_RATES`, `bakery/settings.py:69` = `{"basic": 0, "gold": 10}`)을 일부만 읽는다.

| 화면 | 코드 | 설정을 읽나 | 끝자리 처리 | 호두 깜빠뉴(4,350원) 골드 |
|---|---|---|---|---|
| 상품 목록 회원가 칸 | `catalog/templatetags/member.py:16-18` | 읽음 | 10원 미만 버림 | 3,910원 |
| 상품 상세 회원가 | `catalog/shop_views.py:17-19` | 읽음 | 10원 미만 버림 | 3,910원 |
| 장바구니 단가 | `catalog/shop_views.py:70` | **안 읽음**(`0.9` 고정) | **10원 단위 반올림**(3,915 → 3,920) | 3,920원 |
| 주문 금액 | `catalog/shop_views.py:92` | **안 읽음**(`0.9` 고정) | 10원 미만 버림 | 3,910원 |
| 헤더 배너 문구 | `templates/partials/header_extra.html:11` | **안 읽음**(「10%」 고정) | — | 「골드 회원 10% 할인」 |

- 업무 규칙(`docs/rules-2.md` P2)으로 계산하면 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 **3,910원**이다. 장바구니 단가만 이 값과 다르다. 장바구니는 `float`(`product.price * 0.9`)를 `Decimal`로 바꿔 `ROUND_HALF_UP`으로 반올림하는 다른 방식이다.
- 운영팀이 할인율을 바꾸면 설정을 읽는 목록 · 상세 2곳만 따라가고, 장바구니 · 주문 · 배너 3곳은 그대로다(2/5). 제약 3(할인율 값은 운영팀이 바꾼다)에 어긋난다.
- 원인은 「가격 규칙이 한 곳에 없다」는 것이다. 장바구니 숫자 하나가 틀린 것은 그 결과다.

## 2. 어떻게 고칠까 — 방법 두 가지

| | 방법 A. 가격 규칙을 한 모듈로 모으고 모든 화면이 그 모듈을 부른다 | 방법 B. 화면 코드마다 설정을 읽고 끝자리 처리를 맞춘다 |
|---|---|---|
| 내용 | `catalog/pricing.py`에 `discount_rate(tier)` · `price_for(price, tier)`를 둔다. 목록 필터 · 상세 · 장바구니 · 주문은 `price_for`를 부르고, 배너 할인율은 컨텍스트 프로세서가 `discount_rate`로 넘긴다 | 장바구니 · 주문 · 배너 코드에 설정 읽기와 「10원 미만 버림」 식을 각각 다시 적는다 |
| 바꾸는 파일 | `catalog/pricing.py`(신규) · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html` | `catalog/shop_views.py` · `templates/partials/header_extra.html`(+ 배너 값을 넘길 곳) |
| 계산식 위치 | 1곳 | 목록 · 상세 · 장바구니 · 주문, 4곳(같은 식이 복사된다) |
| 설정 참조 | 1곳(`pricing.py`) | 4곳 이상 |
| 다음에 어긋날 위험 | 낮다 — 규칙을 바꿀 곳이 하나다 | 높다 — 이번 문제가 다시 생기는 구조 그대로다 |
| 제약 4(금액 표시 형식 · 화면 구성) | 지킨다 | 지킨다 |

**추천: 방법 A.** 같은 문제가 생긴 이유가 규칙이 화면마다 복사된 것이라서, 복사본을 하나 더 맞추는 방법 B는 원인을 두고 증상만 고친다. 방법 A는 규칙이 한 곳이라 설정 참조가 1곳이 되고 코드에 숫자를 적은 곳이 없어진다. 재현 테스트 G2(설정 참조 1곳 · 하드코딩 0곳)도 방법 A로만 통과한다. 일반 등급은 할인율이 0이라 정가를 그대로 돌려준다(P1).

## 3. 어디까지 영향이 가나

바꿀 코드마다 쓰는 곳을 검색했다(`git grep`: `member_price` · `member_tier` · `member-banner` · `MEMBER_DISCOUNT_RATES` · `show_member_price`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `catalog/templatetags/member.py:member_price` | `templates/catalog/product_list.html:22` | 상품 목록의 골드 회원가 칸(P2) |
| `catalog/shop_views.py:product_detail` | `templates/catalog/product_detail.html:9` | 상품 상세의 회원가(P2) |
| `catalog/shop_views.py:cart_view` | `templates/catalog/cart.html` | 장바구니의 단가 · 줄 금액 · 합계(P2 · P3) |
| `catalog/shop_views.py:order_create` | 주문 완료 화면 | 주문 완료의 단가 · 합계(P2 · P3) |
| `catalog/context_processors.py:member` | 모든 화면(컨텍스트 프로세서) | 새 값 `member_discount_rate`를 모든 화면에 넘긴다 |
| `templates/partials/header_extra.html:11` | 모든 화면의 헤더 | 골드 배너의 할인율 문구(P4) |

- 일반 등급 화면 전체가 같은 함수를 지난다(P1). 일반 등급에 정가가 그대로 보이는지도 지켜야 한다.
- 컨텍스트 프로세서와 템플릿 필터는 모든 화면이 쓴다. 한 곳이 틀리면 화면 전체에 번진다.

## 4. 범위

- **바꿀 파일:** `catalog/pricing.py` · `catalog/shop_views.py` · `catalog/templatetags/member.py` · `catalog/context_processors.py` · `templates/partials/header_extra.html`
- **건드리지 않을 파일:** `bakery/settings.py`(할인율 값은 운영팀이 바꾼다 — 제약 3) · `catalog/views.py` · `catalog/models.py` · `templates/catalog/` · `reservations/` · `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `docs/` · 테스트
- **고친 코드가 닿는 화면:** 상품 목록의 회원가 칸 · 상품 상세 회원가 · 장바구니 단가와 합계 · 주문 완료 금액 · 헤더 배너
- **영향 요약:** 파일 5개를 바꾸면 목록 · 상세 · 장바구니 · 주문 완료의 골드 금액과 헤더 배너 문구가 영향을 받는다.

## 5. 지킬 기능 후보

`harness/CONTRACT-2.md` 「지킬 기능」 표의 P1~P4와 같다. 영향을 받는 기능은 모두 이 넷 안에 있다.

| 번호 | 기능 |
|---|---|
| P1 | 일반 등급에는 모든 화면에서 정가가 보인다 |
| P2 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 |
| P3 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 |
| P4 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 |
