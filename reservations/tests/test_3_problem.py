"""문제 3 재현 테스트 — 받으면 안 되는 픽업 예약이 들어온다.

고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다. 통과 조건은 검증 기준(harness/CONTRACT-3.md) 「재현 테스트」 표다.
붙인 자리(seam)는 사용자가 보는 예약 결과이고, 기준 시각은 2026-12-01(화) 14:00 서울 시각이다.
기대값은 업무 규칙(docs/rules-3.md)의 결정 테이블로 정한 결과다.
"""

from reservations.tests.flow import saved_counts
from reservations.tests.test_3_features import PickupBase, msg_rp6

CLOSED_MONDAY = "선택한 날(월요일)은 본점 휴무일입니다."


class ClosedWeekdayTests(PickupBase):
    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다
    def test_c1_closed_weekday_is_rejected_without_saving(self):
        message = self.book("2026-12-07", "11:00", 2)  # E2: 12-07(월) 11:00
        self.assertEqual(message, CLOSED_MONDAY, f"E2 월요일 → 규칙으로 정한 안내 「{CLOSED_MONDAY}」, 화면 「{message}」")
        self.assertEqual(saved_counts(), {"reservations": 0, "notifications": 0}, "휴무일 예약은 저장 0건이어야 한다")

    # 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다
    def test_c1_sunday_is_accepted_and_other_weekdays_too(self):
        message = self.book("2026-12-06", "11:00", 2)  # E3: 12-06(일) 11:00
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"E3 일요일은 휴무가 아니다 → 「예약 완료」, 화면 「{message}」")
        message = self.book("2026-12-05", "11:00", 2)  # 토
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"토요일 → 「예약 완료」, 화면 「{message}」")
        # 휴무와 영업시간을 함께 어기면 휴무(RP1) 안내가 먼저다
        message = self.book("2026-12-07", "19:45", 2)
        self.assertEqual(message, CLOSED_MONDAY, f"월요일 19:45 → RP1이 RP2보다 먼저 → 「{CLOSED_MONDAY}」, 화면 「{message}」")


class DailyLimitTests(PickupBase):
    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_other_time_same_day_counts_toward_daily_limit(self):
        self.assertTrue(self.book("2026-12-02", "11:00", 10).startswith("예약 완료"), "먼저 있던 11:00 예약 10개")
        message = self.book("2026-12-02", "12:00", 3)  # E8
        self.assertEqual(message, msg_rp6(2), f"E8 12:00에 3개 → 10 + 3 = 13 > 12 → 「{msg_rp6(2)}」, 화면 「{message}」")
        self.assertEqual(saved_counts()["reservations"], 1, "거절한 예약은 저장하지 않는다")

    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_other_time_same_day_exact_fill_is_accepted(self):
        self.assertTrue(self.book("2026-12-02", "11:00", 10).startswith("예약 완료"), "먼저 있던 11:00 예약 10개")
        message = self.book("2026-12-02", "12:00", 2)  # E9
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"E9 12:00에 2개 → 10 + 2 = 12(딱 채움) → 「예약 완료」, 화면 「{message}」")
        message = self.book("2026-12-02", "15:00", 1)
        self.assertEqual(message, msg_rp6(0), f"한도를 채운 날 15:00에 1개 → 「{msg_rp6(0)}」, 화면 「{message}」")

    # 하루 한도는 시각이 달라도 그날 합계로 센다
    def test_c2_day_is_counted_in_seoul_time(self):
        # 08:00 서울 예약은 UTC로는 전날이다. 서울 날짜로 같은 날이면 더해야 한다
        self.assertTrue(self.book("2026-12-02", "08:00", 10).startswith("예약 완료"), "08:00(UTC 전날) 예약 10개")
        message = self.book("2026-12-02", "19:30", 3)
        self.assertEqual(message, msg_rp6(2), f"같은 서울 날짜 19:30에 3개 → 「{msg_rp6(2)}」, 화면 「{message}」")
        self.assertTrue(self.book("2026-12-03", "08:00", 10).startswith("예약 완료"), "다음 날 08:00은 따로 센다")
