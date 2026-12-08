"""문제 2 재현 테스트 — 골드 회원 금액이 화면마다 다르다.

고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다. 통과 조건은 검증 기준(harness/CONTRACT-2.md) 「재현 테스트」 표다.
붙인 자리(seam)는 사용자가 보는 화면 금액이다. 기대값은 업무 규칙으로 계산한 값이다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        bread = make_category("식빵·하드빵", "bread", display_order=1)
        make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")

    # 장바구니 단가도 상세 화면의 회원가와 같다
    @override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 10})
    def test_c1_cart_unit_matches_detail_price(self):
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        self.assertEqual(
            seen["cart_unit"], seen["detail"],
            f"장바구니 단가 {seen['cart_unit']} · 상세 회원가 {seen['detail']} (규칙: 4,350 × 90 ÷ 100 = 3,915 → 3,910원)",
        )
        self.assertEqual(
            seen["cart_total"], seen["order_total"],
            f"장바구니 합계 {seen['cart_total']} · 주문 금액 {seen['order_total']}",
        )

    # 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다
    def test_g1_all_five_screens_follow_the_setting(self):
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            report = follow_report(screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold"))
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))

    # 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다
    def test_g2_discount_rate_is_read_from_setting_only(self):
        found = source_report()
        message = f"설정 참조 {len(found['setting_reads'])}곳 · 하드코딩 {len(found['literals'])}곳"
        self.assertEqual(len(found["setting_reads"]), 1, message)
        self.assertEqual(len(found["literals"]), 0, message)
