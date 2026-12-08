# 문제 1 원인 분석 — 상품 목록이 상품 수에 비례해 느려진다

고치지 않고 코드를 읽어 정리했다. 근거는 `파일:줄`이다.

## 1. 왜 느린가 (원인)

요청 `/products/` → `catalog/urls.py:9` → 뷰 `catalog/views.py:27 product_list` → 템플릿 `templates/catalog/product_list.html` → 모델 `catalog/models.py`.

- 뷰는 상품 목록만 가져온다(`views.py:29`, 쿼리 1번). 종류 · 재료 · 재고 · 리뷰는 가져오지 않는다.
- 템플릿이 상품 한 줄마다 값을 따로 읽는다. 읽을 때마다 쿼리가 나간다.

| 템플릿 줄 | 읽는 값 | 나가는 쿼리 | 근거 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | 종류 1번 | 종류를 미리 읽지 않음(`views.py:29`) |
| `product_list.html:23` | `product.ingredient_names` | 재료 1번 | `models.py:54` `self.ingredients.order_by("name")` |
| `product_list.html:24` | `product.stock_total` | 재고 1번 | `models.py:62` `self.stocks.filter(...).aggregate(...)` |
| `product_list.html:27` | `product.rating_summary` (두 번 부름) | 리뷰 2번 | `models.py:68` 호출마다 `aggregate` |

- 상품 한 줄에 1 + 1 + 1 + 2 = **5번**.
- 고정 쿼리: 상품 목록(`{{ products|length }}`) 1 · 종류 필터 막대(`category_nav`, `views.py:10`) 1 · 종류를 고른 경우 종류 조회(`views.py:33`) 1.
- 계산: 케이크 3 + 20 × 5 = **103**. 식빵·하드빵 3 + 120 × 5 = **603**. 전체 2 + 600 × 5 = **3,002**. 1단계에서 잰 값(103 · 603 · 3,002)과 같다.
- 원인은 상품마다 쿼리가 나가는 N+1이다. 시간은 쿼리 수에 비례해 늘어난다(1단계 측정: 68ms · 389ms · 1,942ms).

## 2. 어떻게 고칠까 — 방법 두 가지

| | 방법 A. 목록을 만들 때 관련 데이터를 한 번에 미리 읽는다 | 방법 B. 뷰에서 값을 모두 계산해 템플릿에 넘긴다 |
|---|---|---|
| 내용 | 상품 쿼리셋에 종류(`select_related`) · 재료(`prefetch_related`) · 영업 매장 재고 합과 보이는 리뷰의 합 · 수(서브쿼리 주석)를 더한다. 모델의 세 값은 미리 읽은 값이 있으면 그것을 쓴다 | 뷰가 재료 · 재고 · 별점을 규칙대로 직접 계산해 줄마다 넘긴다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` · `templates/catalog/product_list.html` | `catalog/views.py` · `templates/catalog/product_list.html` |
| 쿼리 수 | 케이크 4 · 식빵·하드빵 4 · 전체 3 | 비슷하게 줄어든다 |
| 규칙(R3 · R4 · R5) | 모델 한 곳에 그대로 있다. 상세 화면과 같은 계산을 쓴다 | 뷰에 규칙이 한 벌 더 생긴다. 목록과 상세의 별점 계산이 갈라질 수 있다 |
| 위험 | 재고와 리뷰를 한 쿼리에서 JOIN하면 행이 곱해져 값이 부푼다 → 서브쿼리로 따로 센다 | 모델의 값을 쓰는 상세 화면과 중복 |

**추천: 방법 A.** 규칙이 모델 한 곳에만 있고, 화면 값은 그대로이며, 상세의 별점도 같은 계산을 쓴다. 제약 1(페이지를 나누지 않는다) · 제약 2(화면 결과를 저장해 두지 않는다)를 지킨다. 캐시와 페이지 나누기는 제약 때문에 쓸 수 없다. 방법 B는 파일이 하나 적지만 규칙을 두 곳에 두게 된다.

## 3. 어디까지 영향이 가나

바꿀 코드마다 쓰는 곳을 검색했다(`Grep`: `ingredient_names` · `stock_total` · `rating_summary` · `product_list`).

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 기능 |
|---|---|---|
| `Product.ingredient_names` | `product_list.html:23`만 | 목록의 「주요 재료」 칸 |
| `Product.stock_total` | `product_list.html:24`만 | 목록의 「재고」 칸 |
| `Product.rating_summary` | `product_list.html:27`, **`product_detail.html:21`** | 목록의 「평균 별점」 칸, **상세 화면의 별점** |
| `views.py:product_list` | `urls.py:9` | 목록에 나오는 상품 · 나열 순서 · 「종류」 칸 |
| `product_list.html` | `views.py:40` | 목록의 모든 칸 |

- 고친 코드가 닿는 다른 화면: **상품 상세**(`catalog/shop_views.py:product_detail`이 `rating_summary`를 쓴다 — 쿼리셋은 안 바뀌지만 별점 계산을 목록과 함께 쓴다).
- 홈(`views.py:home`)은 `category_nav`만 쓰고 이번에 바꾸지 않는다. 장바구니 · 주문 화면은 상품 값을 쓰지 않는다.
- 상세 화면의 별점은 화면만 보면 놓친다. 지킬 기능 체크리스트에 ★ 줄로 더해야 한다.

## 4. 건드리지 않을 것

- `catalog/shop_views.py` — 상세 · 장바구니 · 주문 · 회원가(문제 2의 범위). 읽기만 한다.
- `catalog/context_processors.py` · `templates/base.html` · `templates/catalog/home.html` — 회원 등급 · 머리글 · 홈.
- `reservations/` — 픽업 예약(문제 3).
- `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `docs/` — 고치지 않는 폴더.
- 모델 필드와 마이그레이션 — 데이터 구조는 그대로다.

## 5. 조심할 것 (제약과 함정)

- 재고와 리뷰를 한 쿼리에서 함께 JOIN하면 행이 곱해져 값이 부풀려진다. 재고 합과 리뷰 합 · 수를 각각 서브쿼리로 센다.
- 재료는 가나다순 3개까지, 더 있으면 「외 N개」다. 미리 읽으면 DB 정렬이 빠지기 쉬우니 모델에서 정렬한다.
- 별점은 `ROUND_HALF_UP`이다(4.25 → 4.3). Python `round`를 쓰면 4.2가 된다.
- 재고는 영업 중인 매장만 더한다. 휴업 매장은 뺀다.
- 숨김 리뷰는 합과 수에서 뺀다.

## 6. 4단계 수정에서 지킬 것

- 바꿀 파일 3개: `catalog/views.py` · `catalog/models.py` · `templates/catalog/product_list.html`.
- 고친 뒤 쿼리 수가 상품 수와 무관해야 한다(목표: 케이크 4 · 식빵·하드빵 4 · 전체 3).
- 화면 표의 글자(표 해시)가 그대로여야 한다.
