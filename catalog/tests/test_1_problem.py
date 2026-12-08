"""문제 1 재현 테스트 — 상품이 늘어도 목록을 여는 쿼리 수가 늘지 않아야 한다.

고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다. 통과 조건은 검증 기준 「재현 테스트」 G1이다.
"""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store

MAX_QUERIES = 8


class ProductListQueryCountTests(TestCase):
    def count_queries(self, url="/products/"):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        category = make_category("대량", "bulk", display_order=1)
        stores = [make_store(), make_store(), make_store(is_open=False)]
        make_products(5, category=category, stores=stores)
        few = self.count_queries()
        make_products(20, category=category, stores=stores)
        many = self.count_queries()
        self.assertEqual(
            many, few,
            f"상품 5개 → 쿼리 {few}개, 상품 25개 → 쿼리 {many}개({many - few}개 증가)",
        )
        self.assertLessEqual(many, MAX_QUERIES, f"상품 25개 → 쿼리 {many}개(기준 {MAX_QUERIES}개 이하)")
