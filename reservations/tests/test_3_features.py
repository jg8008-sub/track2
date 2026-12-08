"""문제 3 회귀 테스트 — 픽업 예약에서 고친 뒤에도 그대로여야 하는 기능.

붙인 자리(seam)는 사용자가 보는 예약 결과(reservations/tests/flow.py의 reserve)다.
기준 시각은 업무 규칙의 예시와 같은 2026-12-01(화) 14:00 서울 시각으로 고정한다.
기대값은 업무 규칙(docs/rules-3.md)의 결정 테이블로 정한 결과다. 지금 화면 값을 베낀 것이 아니다.
날짜는 화~토요일로 잡는다 — 월요일 · 일요일은 이번에 고칠 휴무 요일 판단(재현 테스트 C1)이 걸려 있다.
각 테스트 바로 위 주석은 검증 기준(harness/CONTRACT-3.md) 「지킬 기능」 표의 기능 이름이다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
SLUG = "walnut-campagne"

MSG_RP2 = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_RP3 = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_RP4 = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_RP5 = "한 번에 1~10개까지 예약할 수 있습니다."


def msg_rp6(left):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {left}개)."


class PickupBase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)  # 08:00~20:00, 월요일 휴무
        make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug=SLUG)
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)

    def book(self, pickup_date, pickup_time, quantity, now=NOW):
        with frozen_now(now):
            return reserve(self.client, self.store, SLUG, quantity, pickup_date, pickup_time)["message"]

    def assertBooked(self, message, text):
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"{text}: 「예약 완료」여야 하는데 「{message}」")

    def assertRejected(self, message, expected, text):
        self.assertEqual(message, expected, f"{text}: 규칙으로 정한 안내 「{expected}」, 화면 「{message}」")


class PickupFeatureTests(PickupBase):
    # 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다
    def test_ok_valid_reservation_is_saved_with_notification(self):
        message = self.book("2026-12-02", "11:00", 2)  # E1
        self.assertBooked(message, "E1 12-02(수) 11:00 2개")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1}, "예약 1건과 알림 1건이 저장되어야 한다")

    # 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다
    def test_ok_rejected_reservation_saves_nothing(self):
        message = self.book("2026-12-02", "11:00", 11)  # E7
        self.assertRejected(message, MSG_RP5, "E7 수량 11개")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0}, "거절하면 아무것도 저장하지 않는다")

    # 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다
    def test_rp2_pickup_time_within_opening_hours_until_30_minutes_before_close(self):
        self.assertRejected(self.book("2026-12-02", "19:45", 2), MSG_RP2, "E4 19:45")
        self.assertRejected(self.book("2026-12-02", "19:31", 1), MSG_RP2, "19:31(마감 30분 전을 1분 넘김)")
        self.assertRejected(self.book("2026-12-02", "07:59", 1), MSG_RP2, "07:59(여는 시각 1분 전)")
        self.assertBooked(self.book("2026-12-02", "19:30", 1), "19:30(마감 30분 전 시각 포함)")
        self.assertBooked(self.book("2026-12-02", "08:00", 1), "08:00(여는 시각 포함)")

    # 픽업은 지금부터 2시간 뒤부터 받는다
    def test_rp3_pickup_at_least_two_hours_from_now(self):
        self.assertRejected(self.book("2026-12-01", "15:30", 2), MSG_RP3, "E5 지금 14:00 → 15:30")
        self.assertRejected(self.book("2026-12-01", "15:59", 1), MSG_RP3, "15:59(2시간 뒤보다 1분 이름)")
        self.assertBooked(self.book("2026-12-01", "16:00", 1), "16:00(정확히 2시간 뒤 포함)")

    # 픽업 날짜는 오늘부터 7일 이내만 받는다
    def test_rp4_pickup_date_within_seven_days(self):
        self.assertRejected(self.book("2026-12-09", "11:00", 2), MSG_RP4, "E6 8일째(12-09)")
        self.assertBooked(self.book("2026-12-08", "11:00", 2), "7일째(12-08) 포함")
        self.assertRejected(self.book("2026-11-30", "11:00", 1), MSG_RP4, "어제(11-30)")

    # 한 번에 1~10개만 받는다
    def test_rp5_quantity_between_one_and_ten(self):
        self.assertRejected(self.book("2026-12-02", "11:00", 11), MSG_RP5, "11개")
        self.assertRejected(self.book("2026-12-02", "11:00", 0), MSG_RP5, "0개")
        self.assertBooked(self.book("2026-12-02", "11:00", 10), "10개 포함")
        self.assertBooked(self.book("2026-12-03", "11:00", 1), "1개 포함")

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다
    def test_rp6_same_time_reservations_over_daily_limit_are_rejected(self):
        self.assertBooked(self.book("2026-12-02", "11:00", 10), "먼저 있던 예약 10개(한도 12개)")
        self.assertRejected(self.book("2026-12-02", "11:00", 3), msg_rp6(2), "같은 11:00에 3개 → 10 + 3 = 13 > 12")
        self.assertBooked(self.book("2026-12-02", "11:00", 2), "같은 11:00에 2개 → 10 + 2 = 12(한도를 딱 채움)")
        self.assertRejected(self.book("2026-12-02", "11:00", 1), msg_rp6(0), "한도를 채운 뒤 1개 → 남은 수량 0개")
        self.assertBooked(self.book("2026-12-03", "11:00", 10), "다른 날(12-03)은 따로 센다")

    # 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다
    def test_rp6_default_limit_applies_when_no_capacity_row(self):
        DailyCapacity.objects.all().delete()  # 한도 행이 없으면 기본 한도 20개
        self.assertBooked(self.book("2026-12-02", "11:00", 10), "10개")
        self.assertBooked(self.book("2026-12-02", "11:00", 10), "10 + 10 = 20(기본 한도를 딱 채움)")
        self.assertRejected(self.book("2026-12-02", "11:00", 1), msg_rp6(0), "20개 뒤 1개 → 남은 수량 0개")

    # 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다
    def test_prio_only_the_highest_priority_message_is_shown(self):
        # 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6)
        self.assertRejected(self.book("2026-12-09", "19:45", 11), MSG_RP5, "수량 11 + 8일째 + 19:45 → RP5")
        self.assertRejected(self.book("2026-12-09", "19:45", 2), MSG_RP4, "8일째 + 19:45 → RP4")
        self.assertRejected(self.book("2026-12-01", "07:00", 2), MSG_RP2, "오늘 07:00(영업시간 밖 + 2시간 안) → RP2")
        self.assertBooked(self.book("2026-12-01", "16:30", 10), "오늘 16:30 10개")
        self.assertBooked(self.book("2026-12-01", "16:30", 2), "오늘 16:30 2개(한도 12개 채움)")
        self.assertRejected(self.book("2026-12-01", "15:30", 1), MSG_RP3, "한도가 찬 날 15:30(2시간 안) → RP3")
        self.assertBooked(self.book("2026-12-02", "11:00", 10), "12-02 11:00 10개")
        self.assertBooked(self.book("2026-12-02", "11:00", 2), "12-02 11:00 2개(한도 채움)")
        self.assertRejected(self.book("2026-12-02", "19:45", 2), MSG_RP2, "한도가 찬 날 19:45(영업시간 밖) → RP2")
