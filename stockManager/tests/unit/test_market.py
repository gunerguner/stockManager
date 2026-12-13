from datetime import datetime, timedelta

from django.core.cache import cache

from backend.common.domain.calendar import TZ_SHANGHAI
from backend.common.domain.market import (
    Market,
    code_to_market,
    is_hk_code,
    split_codes_by_market,
)
from backend.services.cache import refresh as refresh_policy


def test_is_hk_code_only_matches_hk_plus_five_digits():
    assert is_hk_code("hk00700") is True
    assert is_hk_code("HK00700") is False
    assert is_hk_code("hk700") is False
    assert is_hk_code("sh600519") is False
    assert is_hk_code("") is False


def test_code_to_market_and_split():
    assert code_to_market("hk00700") == Market.HK
    assert code_to_market("sh600519") == Market.CN
    assert code_to_market("sz000001") == Market.CN
    cn, hk = split_codes_by_market(["sh600519", "hk00700", "bj430047"])
    assert cn == ["sh600519", "bj430047"]
    assert hk == ["hk00700"]


def _set_price_timestamp(seconds_ago: int) -> None:
    ts = datetime.now(TZ_SHANGHAI) - timedelta(seconds=seconds_ago)
    refresh_policy.set_price_timestamp(Market.CN, ts.isoformat())


def _freeze_now(monkeypatch, now: datetime) -> None:
    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return now if tz is None else now.astimezone(tz)

    monkeypatch.setattr(refresh_policy, "datetime", _Clock)


def _off_hours(monkeypatch) -> None:
    monkeypatch.setattr(refresh_policy, "is_in_trading_hours", lambda market: False)


def test_price_stale_without_timestamp():
    cache.clear()
    assert refresh_policy.is_price_stale(Market.CN) is True


def test_price_fresh_within_trading_window(monkeypatch):
    cache.clear()
    monkeypatch.setattr(refresh_policy, "is_in_trading_hours", lambda market: True)
    _set_price_timestamp(seconds_ago=2)
    assert refresh_policy.is_price_stale(Market.CN) is False


def test_price_stale_beyond_trading_window(monkeypatch):
    cache.clear()
    monkeypatch.setattr(refresh_policy, "is_in_trading_hours", lambda market: True)
    _set_price_timestamp(seconds_ago=10)
    assert refresh_policy.is_price_stale(Market.CN) is True


def test_price_stale_after_trading_session_passed(monkeypatch):
    """非交易时段看是否跨过交易时段：周一收盘后的报价，到周二收盘后过期。"""
    cache.clear()
    _off_hours(monkeypatch)
    _freeze_now(monkeypatch, datetime(2026, 12, 8, 20, 0, tzinfo=TZ_SHANGHAI))
    refresh_policy.set_price_timestamp(
        Market.CN, datetime(2026, 12, 7, 16, 0, tzinfo=TZ_SHANGHAI).isoformat()
    )
    assert refresh_policy.is_price_stale(Market.CN) is True


def test_price_fresh_over_weekend_when_no_session_passed(monkeypatch):
    """周五收盘后的报价，到周日仍未再开盘，不算过期。"""
    cache.clear()
    _off_hours(monkeypatch)
    _freeze_now(monkeypatch, datetime(2026, 12, 13, 22, 0, tzinfo=TZ_SHANGHAI))
    refresh_policy.set_price_timestamp(
        Market.CN, datetime(2026, 12, 11, 16, 0, tzinfo=TZ_SHANGHAI).isoformat()
    )
    assert refresh_policy.is_price_stale(Market.CN) is False
