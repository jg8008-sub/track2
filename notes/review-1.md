# 문제 1 코드 리뷰 (review-diff — 대화를 모르는 서브에이전트가 baseline-1부터의 diff를 읽고 검사를 돌린 결과)

**결론: 막는 지적 없음.** 범위 · 기능 · 요청 조건을 지켰고 직접 돌린 검사가 통과했다. 참고 2건만 있다.

## 확인 결과

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 바뀐 파일이 승인한 「바꿀 파일」 안에만 있다 | 맞다 | `git status` · `git diff baseline-1 --stat`: `catalog/models.py` · `catalog/views.py` · `templates/catalog/product_list.html` 3개뿐 |
| 범위 | `catalog/tests/`와 `harness/`의 .py가 그대로다 | 맞다 | `git diff baseline-1 --stat -- harness catalog/tests`가 비어 있다 |
| 범위 | 건드리지 않을 파일(shop_views · seeding · diagnostics 등)이 그대로다 | 맞다 | diff에 나오지 않는다 |
| 기능 | 「영향 범위」 표의 기능마다 테스트가 통과한다 | 맞다 | `[영향 범위] 바꿀 코드 7곳 → 영향을 받는 기능 8개 · 그중 테스트가 없는 기능 0개` |
| 기능 | 회귀 테스트 | 통과 | `[회귀 테스트] 8개 중 8개 통과` (상세 별점 포함) |
| 기능 | 재현 테스트 | 통과 | `[재현 테스트] 1개 중 1개 통과` |
| 기능 | Django 점검 · 마이그레이션 | 이상 없음 | `manage.py check` no issues · `makemigrations --check --dry-run` No changes detected |
| 요청 | 상품이 늘어도 시간이 늘지 않는다 | 맞다 | `catalog/models.py:41-58` `for_list()`가 종류(`select_related`) · 재료(`prefetch_related`) · 서브쿼리 주석 3개를 쓴다 |
| 요청 | 값과 형식이 R1~R7 그대로다 | 맞다 | 회귀 테스트 통과, `ROUND_HALF_UP` 그대로(`models.py:100`) |
| 요청 | 제약 1 · 2 | 지켰다 | 페이지 나누기 · 캐시 없음, 매 요청 DB에서 읽는다(`views.py:29`) |
| 일반성 | 테스트 데이터에 맞춘 분기 · 상수 | 없다 | 규칙 그대로의 집계뿐 |
| 정확성 | JOIN 부풀림 · 휴업 매장 · 숨김 리뷰 · 행 없음 · 정렬 · 반올림 | 맞다 | 재고 · 리뷰를 각각 `OuterRef` 서브쿼리로 센다(`models.py:46-47`), `Coalesce(..., 0)`, 재료는 `sorted`(`models.py:76`) |

## 지적

**막는 지적**: 없음

**참고**
1. `templates/catalog/product_list.html:27-29` — `rating_summary`를 `{% with %}`로 한 번만 읽는다. 바꿀 파일 범위 안이고, 이후 수정에서도 유지해야 한다.
2. 기본 매니저가 `ProductQuerySet.as_manager()`로 바뀌었다. `Product.objects`의 다른 사용처를 diff만으로 모두 확인하지는 못했다(추측). `for_list()`는 목록 뷰에서만 쓰고 마이그레이션도 변하지 않아 영향은 없다고 본다.

## 확인 방법 메모

- 한글 출력이 깨져 `PYTHONUTF8=1`을 붙여 다시 돌렸다.
- 리뷰어는 한 줄 검사만 해서 `--label after`의 `[범위]` 줄은 직접 보지 못했다. 그 줄은 수정한 쪽이 돌린 출력에서 확인했다(통과).
