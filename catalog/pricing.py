"""회원가 규칙(업무 규칙 docs/rules-2.md P1 · P2) — 금액을 보여 주는 모든 화면이 이 모듈을 거친다.

할인율은 운영 설정 MEMBER_DISCOUNT_RATES 한 곳에서만 읽고, 끝자리 처리도 여기서만 한다.
화면 코드(뷰 · 템플릿)는 할인 숫자나 계산식을 직접 적지 않고 아래 두 함수를 부른다.
"""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 설정에 없는 등급은 할인이 없다."""
    return settings.MEMBER_DISCOUNT_RATES.get(tier, 0)


def price_for(price, tier):
    """정가를 회원 등급에 맞는 단가(원)로 바꾼다.

    할인이 없으면 정가 그대로(P1), 있으면 정가 × (100 − 할인율) ÷ 100에서 10원 미만을 버린다(P2).
    """
    rate = discount_rate(tier)
    if not rate:
        return price
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10
