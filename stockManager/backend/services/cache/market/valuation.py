"""每股估值指标缓存（epsTtm / bvps，价格无关）

A 股与港股统一走百度 opendata：A 股 market=ab，港股 market=hk。
base_close 取实时行情的 yesterdayClose，epsTtm=close/peTTM、bvps=close/pbMRQ。
"""
from concurrent.futures import ThreadPoolExecutor

from django.core.cache import cache

from backend.common import logger
from backend.common.cache import Cache
from backend.common.domain.market import to_baidu_params
from backend.common.types import RealtimePriceDict, ValuationData
from backend.datasource import fetch_indicator
from backend.services.cache import keys

_VALUATION_TIMEOUT = 5
_MAX_WORKERS = 16
# (百度指标名, ValuationData 字段名)
_INDICATOR_KEYS: tuple[tuple[str, str], ...] = (("市盈率(TTM)", "epsTtm"), ("市净率", "bvps"))


def _valuation_from_pe_pb(
    base_close: float | None,
    pe_ttm: float | None,
    pb: float | None,
) -> ValuationData:
    eps_ttm: float | None = None
    bvps: float | None = None
    if base_close and pe_ttm and pe_ttm != 0:
        eps_ttm = base_close / pe_ttm
    if base_close and pb and pb != 0:
        bvps = base_close / pb
    return ValuationData(epsTtm=eps_ttm, bvps=bvps)


def _cache_valuation(code: str, entry: ValuationData) -> None:
    cache.set(keys.KEY_VALUATION.format(code=code), entry, keys.TTL_VALUATION)


def get_cached_valuations(codes: list[str]) -> tuple[dict[str, ValuationData], list[str]]:
    """批量读缓存，返回 (已命中, 未命中 code 列表)。"""
    result: dict[str, ValuationData] = {}
    missing: list[str] = []
    if not codes:
        return result, missing

    cache_keys = [keys.KEY_VALUATION.format(code=code) for code in codes]
    batch = Cache.get_many(cache_keys)
    for code, cache_key in zip(codes, cache_keys, strict=False):
        if (cached := batch.get(cache_key)) is not None:
            result[code] = cached
        else:
            missing.append(code)
    return result, missing


def _fetch_indicator(code: str, price_map: RealtimePriceDict, indicator: str) -> float | None:
    """单个百度估值指标；缺昨收、无法定位市场或请求失败返回 None。"""
    try:
        base_close = (price_map.get(code) or {}).get("yesterdayClose")
        if not base_close or (baidu := to_baidu_params(code)) is None:
            return None
        market, pure_code = baidu
        return fetch_indicator(pure_code, market, indicator, timeout=_VALUATION_TIMEOUT)
    except Exception as e:
        logger.warning(f"估值拉取失败 {code} {indicator}: {e}")
        return None


def fetch_and_cache_valuations(
    codes: list[str],
    price_map: RealtimePriceDict,
) -> dict[str, ValuationData]:
    """有界并发拉取估值（PE/PB 逐指标并行）并写缓存（A 股与港股统一走百度）。"""
    if not codes:
        return {}

    values: dict[tuple[str, str], float | None] = {}
    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        futures = {
            (code, key): executor.submit(_fetch_indicator, code, price_map, indicator)
            for code in codes
            for indicator, key in _INDICATOR_KEYS
        }
        for (code, key), future in futures.items():
            values[(code, key)] = future.result()

    result: dict[str, ValuationData] = {}
    for code in codes:
        base_close = (price_map.get(code) or {}).get("yesterdayClose")
        entry = _valuation_from_pe_pb(
            base_close,
            values[(code, "epsTtm")],
            values[(code, "bvps")],
        )
        _cache_valuation(code, entry)
        result[code] = entry
    return result
