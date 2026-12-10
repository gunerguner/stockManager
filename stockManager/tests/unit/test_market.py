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
    """非交易时段沿用跨会话判断：上次拉价在昨日 → 过期。"""
    cache.clear()
    monkeypatch.setattr(refresh_policy, "is_in_trading_hours", lambda market: False)
    _set_price_timestamp(seconds_ago=86400)
    assert refresh_policy.is_price_stale(Market.CN) is True
