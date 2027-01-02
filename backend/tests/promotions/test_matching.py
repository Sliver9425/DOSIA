from datetime import date

import pytest

from app.contexts.promotions.domain.models import InvalidPromotionError, normalize
from tests.promotions.fakes import promo


def test_normalize_ignores_case_accents_and_punctuation() -> None:
    assert normalize("  Losartán-POTÁSICO, 50 mg. ") == "losartan potasico 50 mg"
    assert normalize("Ñandú") == "nandu"


def test_promotions_match_whole_words_and_respect_their_validity_and_rules() -> None:
    promotion = promo(keywords=("Losartán", "ácido fólico"))
    assert promotion.keywords == ("losartan", "acido folico")
    assert promotion.matches("LOSARTAN POTÁSICO 50 mg")
    assert promotion.matches("Ácido fólico 5 mg")
    assert not promotion.matches("Losartanol 10 mg")  # no coincide a mitad de palabra
    assert not promotion.matches("Metformina 850 mg")

    dated = promo(valid_from=date(2027, 1, 1), valid_until=date(2027, 1, 31))
    days = (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 31), date(2027, 2, 1))
    assert [dated.is_valid_on(day) for day in days] == [False, True, True, False]

    invalid_cases = (
        {"keywords": ()},
        {"keywords": ("  ",)},
        {"discount_percent": 0},
        {"discount_percent": 91},
        {"valid_from": date(2027, 2, 1), "valid_until": date(2027, 1, 1)},
        {"title": ""},
    )
    for overrides in invalid_cases:
        with pytest.raises(InvalidPromotionError):
            promo(**overrides)