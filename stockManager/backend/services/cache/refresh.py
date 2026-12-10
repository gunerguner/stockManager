"""行情刷新策略（交易时段、价格时间戳、缓存失效判断）"""
from collections.abc import Iterable
from datetime import datetime

from django.core.cache import cache

from backend.common.domain.calendar import TZ_SHANGHAI, TradingCalendar
from backend.common.domain.market import Market
from backend.services.cache import keys


def is_in_trading_hours(market: Market) -> bool:
    return TradingCalendar.is_in_trading_hours_at(datetime.now(TZ_SHANGHAI), market)


def any_market_in_trading_hours(markets: Iterable[Market]) -> bool:
    return any(is_in_trading_hours(m) for m in markets)


def get_price_timestamp(market: Market) -> str | None:
    return cache.get(keys.KEY_STOCK_PRICE_TIMESTAMP.format(market=market.value))


def set_price_timestamp(market: Market, timestamp: str) -> None:
    cache.set(
        keys.KEY_STOCK_PRICE_TIMESTAMP.format(market=market.value),
        timestamp,
        keys.TTL_STOCK_PRICE,
    )


def _parse_price_timestamp(ts: str) -> datetime:
    last_time = datetime.fromisoformat(ts)
    if last_time.tzinfo is None:
        return last_time.replace(tzinfo=TZ_SHANGHAI)
    return last_time.astimezone(TZ_SHANGHAI)


def is_price_stale(market: Market, *, fresh_seconds: int = keys.PRICES_FRESH_SECONDS) -> bool:
    """行情是否需要回源：交易时段内按秒级新鲜窗口；非交易时段按是否跨过任意交易时段。"""
    if not (ts := get_price_timestamp(market)):
        return True
    last_time = _parse_price_timestamp(ts)
    now = datetime.now(TZ_SHANGHAI)
    if is_in_trading_hours(market):
        return (now - last_time).total_seconds() >= fresh_seconds
    return TradingCalendar.is_trading_time_passed(last_time, now, market)
