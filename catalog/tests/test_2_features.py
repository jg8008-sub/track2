"""문제 2 회귀 테스트 — 골드 회원가에서 고친 뒤에도 그대로여야 하는 기능.

붙인 자리(seam)는 사용자가 보는 화면 금액이다(catalog/tests/pricing_flow.py의 screen_prices).
기대값은 업무 규칙(docs/rules-2.md P1~P4)으로 계산한 값이다. 지금 화면 값을 베낀 것이 아니다.
각 테스트 바로 위 주석은 검증 기준(harness/CONTRACT-2.md) 「지킬 기능」 표의 기능 이름이다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices

RATES_10 = {"basic": 0, "gold": 10}


def won(amount):
    return f"{amount:,}원"


def gold_price(price, rate=10):
    """P2: 정가 × (100 − 할인율) ÷ 100, 10원 미만 버림."""
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10


class MemberPriceFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        # 버릴 끝자리가 있는 정가(4,350 · 2,990)와 없는 정가(5,000)를 둘 다 넣는다
        cls.products = {
            "walnut-campagne": make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne"),
            "round-5000": make_product("오천 빵", bread, price=5000, slug="round-5000"),
            "odd-2990": make_product("이천구백구십 빵", bread, price=2990, slug="odd-2990"),
        }

    # 일반 등급에는 모든 화면에서 정가가 보인다
    @override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
    def test_p1_basic_tier_sees_list_price_on_every_screen(self):
        for slug, product in self.products.items():
            with self.subTest(slug=slug):
                seen = screen_prices(self.client, slug, quantity=2, tier="basic")
                price = won(product.price)
                for screen in ("list", "detail", "cart_unit", "order_unit"):
                    self.assertEqual(seen[screen], price, f"일반 등급 {slug} {screen} 화면 {seen[screen]}, 정가 {price}")
                total = won(product.price * 2)
                self.assertEqual(seen["cart_total"], total, f"일반 등급 {slug} 장바구니 합계 {seen['cart_total']}, 규칙 {total}")
                self.assertEqual(seen["order_total"], total, f"일반 등급 {slug} 주문 금액 {seen['order_total']}, 규칙 {total}")

    # 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다
    @override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
    def test_p2_gold_price_is_discounted_and_floored_to_ten_won(self):
        # 규칙의 예시: 4,350 → 3,915 → 3,910 / 5,000 → 4,500 / 2,990 → 2,691 → 2,690
        for slug, expected in {"walnut-campagne": 3910, "round-5000": 4500, "odd-2990": 2690}.items():
            with self.subTest(slug=slug):
                self.assertEqual(gold_price(self.products[slug].price), expected, "테스트의 계산식이 규칙의 예시와 다르다")
                seen = screen_prices(self.client, slug, quantity=2, tier="gold")
                # 장바구니 단가는 재현 테스트(C1)가 본다. 여기서는 목록 · 상세 · 주문 단가가 규칙대로인지 본다
                for screen in ("list", "detail", "order_unit"):
                    self.assertEqual(seen[screen], won(expected), f"골드 {slug} {screen} 화면 {seen[screen]}, 규칙 {won(expected)}")

    # 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다
    @override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
    def test_p3_line_amount_is_unit_times_quantity(self):
        def amount(text):
            return int(text.replace(",", "").replace("원", ""))

        for quantity in (1, 2, 3):
            with self.subTest(quantity=quantity):
                seen = screen_prices(self.client, "walnut-campagne", quantity=quantity, tier="gold")
                cart_line = amount(seen["cart_unit"]) * quantity
                self.assertEqual(amount(seen["cart_line"]), cart_line,
                                 f"수량 {quantity}개: 장바구니 줄 금액 {seen['cart_line']}, 단가 {seen['cart_unit']} × {quantity} = {won(cart_line)}")
                self.assertEqual(amount(seen["cart_total"]), cart_line,
                                 f"수량 {quantity}개: 장바구니 합계 {seen['cart_total']}, 줄 금액 {won(cart_line)}")
                order_total = amount(seen["order_unit"]) * quantity
                self.assertEqual(amount(seen["order_total"]), order_total,
                                 f"수량 {quantity}개: 주문 금액 {seen['order_total']}, 단가 {seen['order_unit']} × {quantity} = {won(order_total)}")

    # 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다
    @override_settings(MEMBER_DISCOUNT_RATES=RATES_10)
    def test_p4_banner_shows_the_applied_rate(self):
        gold = screen_prices(self.client, "walnut-campagne", quantity=1, tier="gold")
        self.assertEqual(gold["banner"], "골드 회원 10% 할인", f"할인율 10% 골드 배너 {gold['banner']!r}")
        basic = screen_prices(self.client, "walnut-campagne", quantity=1, tier="basic")
        self.assertEqual(basic["banner"], "", f"일반 등급은 배너가 없어야 하는데 {basic['banner']!r}")
