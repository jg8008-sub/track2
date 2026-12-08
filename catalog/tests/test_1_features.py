"""문제 1 회귀 테스트 — 상품 목록에서 고친 뒤에도 그대로여야 하는 기능.

기대값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 지금 화면 값을 베낀 것이 아니다.
각 테스트 바로 위 주석은 검증 기준(harness/CONTRACT-1.md) 「지킬 기능」 표의 기능 이름이다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


class ProductListFeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake", display_order=1)
        for name in ["가 케이크", "나 케이크", "다 케이크"]:
            make_product(name, cake)
        make_product("라 케이크(판매 중지)", cake, is_active=False)
        rows = list_rows(self.client)
        self.assertEqual(names(rows), ["가 케이크", "나 케이크", "다 케이크"],
                         f"판매 중 3개 + 판매 중지 1개 → 3줄이어야 하는데 {len(rows)}줄: {names(rows)}")

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_sorted_by_category_order_then_name(self):
        # 종류 이름순(식빵 < 케이크)과 표시 순서(케이크 1, 식빵 2)가 다르고, 저장 순서도 정답과 다르게 넣는다
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("가 식빵", bread)
        make_product("호두 롤", cake)
        make_product("녹차 롤", cake)
        make_product("우유 식빵", bread)
        rows = list_rows(self.client)
        self.assertEqual(names(rows), ["녹차 롤", "호두 롤", "가 식빵", "우유 식빵"],
                         f"종류 순서(케이크 → 식빵), 같은 종류는 이름순이어야 하는데: {names(rows)}")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_and_limited_to_three(self):
        cake = make_category("케이크", "cake")
        make_product("재료3개", cake, ingredients=["우유", "밀가루", "녹차"])
        make_product("재료4개", cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("재료5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        make_product("재료없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재료3개"]["ingredients"], "녹차, 밀가루, 우유",
                         f"재료 3개 → 외 N개 없이 가나다순 3개: {rows['재료3개']['ingredients']}")
        self.assertEqual(rows["재료4개"]["ingredients"], "밀가루, 버터, 설탕 외 1개",
                         f"재료 4개 → 3개 + 외 1개: {rows['재료4개']['ingredients']}")
        self.assertEqual(rows["재료5개"]["ingredients"], "달걀, 밀가루, 버터 외 2개",
                         f"재료 5개 → 3개 + 외 2개: {rows['재료5개']['ingredients']}")
        self.assertEqual(rows["재료없음"]["ingredients"], "", f"재료 없음 → 빈 칸: {rows['재료없음']['ingredients']!r}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_only_open_stores(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        # 리뷰가 여럿인 상품에서도 합이 부풀지 않아야 한다
        make_product("합계", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)], reviews=[4, 5, (1, True)])
        make_product("휴업만", cake, stocks=[(suwon, 5)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["합계"]["stock"], "7개", f"본점 3 + 강남점 4 (수원점 휴업 10 제외) = 7개: {rows['합계']['stock']}")
        self.assertEqual(rows["휴업만"]["stock"], "품절", f"영업 매장 0 + 휴업 매장 5 → 품절: {rows['휴업만']['stock']}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_soldout_when_zero_and_not_when_one(self):
        cake = make_category("케이크", "cake")
        main = make_store("본점")
        make_product("재고0개", cake, stocks=[(main, 0)])
        make_product("재고1개", cake, stocks=[(main, 1)])
        make_product("재고행없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재고0개"]["stock"], "품절", f"영업 매장 재고 0개 → 품절: {rows['재고0개']['stock']}")
        self.assertEqual(rows["재고1개"]["stock"], "1개", f"영업 매장 재고 1개 → 1개: {rows['재고1개']['stock']}")
        self.assertEqual(rows["재고행없음"]["stock"], "품절", f"재고 행이 없으면 품절: {rows['재고행없음']['stock']}")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_and_rounds_half_up(self):
        cake = make_category("케이크", "cake")
        # 보이는 4, 4, 5, 4 + 숨김 1 → (4+4+5+4)/4 = 4.25 → 학교 반올림 4.3, 리뷰 수 4
        make_product("평균", cake, reviews=[4, 4, 5, 4, (1, True)])
        make_product("리뷰1개", cake, reviews=[5])
        make_product("리뷰0개", cake)
        make_product("숨김만", cake, reviews=[(2, True)])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["평균"]["rating"], "4.3 (4)", f"숨김 1개 빼고 4.25 → 4.3 (4): {rows['평균']['rating']}")
        self.assertEqual(rows["리뷰1개"]["rating"], "5.0 (1)", f"리뷰 1개(5점) → 5.0 (1): {rows['리뷰1개']['rating']}")
        self.assertEqual(rows["리뷰0개"]["rating"], "리뷰 없음", f"리뷰 0개 → 리뷰 없음: {rows['리뷰0개']['rating']}")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음", f"숨김 리뷰만 있으면 리뷰 없음: {rows['숨김만']['rating']}")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail_page(self):
        cake = make_category("케이크", "cake")
        product = make_product("링크 케이크", cake, slug="cake-001")
        rows = list_rows(self.client)
        self.assertEqual(rows[0]["href"], "/products/cake-001/", f"slug cake-001 → /products/cake-001/: {rows[0]['href']}")
        response = self.client.get(rows[0]["href"])
        self.assertEqual(response.status_code, 200, f"상세 화면 응답 코드 {response.status_code}")
        self.assertContains(response, product.name)

    # 재고나 리뷰를 바꾸면 새로 고침에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("호두 롤", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4])
        row = by_name(list_rows(self.client))["호두 롤"]
        self.assertEqual((row["stock"], row["rating"]), ("7개", "4.0 (1)"), f"처음 값: {row['stock']} · {row['rating']}")
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        Review.objects.create(product=product, rating=5)
        row = by_name(list_rows(self.client))["호두 롤"]
        self.assertEqual(row["stock"], "12개", f"본점 3 → 8로 바꾼 뒤 새로 고침 → 8 + 4 = 12개: {row['stock']}")
        self.assertEqual(row["rating"], "4.5 (2)", f"리뷰 5점을 더한 뒤 → (4+5)/2 = 4.5 (2): {row['rating']}")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake")
        make_product("평균", cake, reviews=[4, 4, 5, 4, (1, True)], slug="avg")
        make_product("없음", cake, slug="none")
        make_product("한개", cake, reviews=[5], slug="one")
        expected = {"avg": "4.3 (4)", "none": "리뷰 없음", "one": "5.0 (1)"}
        rows = {row["slug"]: row for row in list_rows(self.client)}
        for slug, value in expected.items():
            found = RATING_HEAD.search(self.client.get(f"/products/{slug}/").content.decode("utf-8"))
            detail = " ".join(found.group(1).split()) if found else None
            self.assertEqual(detail, value, f"상세({slug}) 별점 {detail!r}, 규칙으로 계산한 값 {value!r}")
            self.assertEqual(rows[slug]["rating"], value, f"목록({slug}) 별점 {rows[slug]['rating']!r}, 규칙으로 계산한 값 {value!r}")
