"""港币即期汇率缓存与刷新策略"""
from collections.abc import Iterable

from django.core.cache import cache

from backend.common.domain.market import markets_in_codes
from backend.datasource.exchangeRate import fetch_hkd_cny_rate
from backend.services.cache import keys
from backend.services.cache import refresh as refresh_policy


def get_hkd_cny_rate(user_codes: Iterable[str]) -> float:
    if (cached := cache.get(keys.KEY_FX_HKD_CNY)) is not None:
        return float(cached)

    rate = fetch_hkd_cny_rate()
    ttl = (
        keys.TTL_FX_FRESH
        if refresh_policy.any_market_in_trading_hours(markets_in_codes(user_codes))
        else keys.TTL_FX
    )
    cache.set(keys.KEY_FX_HKD_CNY, rate, ttl)
    return rate
