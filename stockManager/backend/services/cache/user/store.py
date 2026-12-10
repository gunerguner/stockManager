"""用户数据与计算结果缓存"""
from typing import Iterable, cast

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from backend.common import logger
from backend.common.cache import Cache
from backend.common.domain.market import markets_in_codes
from backend.common.types import CalculatedResult, CashFlowData, CashFlowList, NavAnalysisResult, OperationDict
from backend.common.utils import format_operations
from backend.models import CashFlow, Info, Operation
from backend.services.cache import keys
from backend.services.cache import refresh as refresh_policy
from backend.services.cache.user import codec as operation_codec


def _get_user_operations_cache(user: User) -> OperationDict | None:
    key = keys.KEY_USER_OPERATIONS.format(user_id=user.pk)
    data = cache.get(key)
    if not data:
        return None
    try:
        return operation_codec.deserialize_operations(data, user)
    except Exception:
        logger.warning("用户操作缓存反序列化失败，回源数据库 user_id=%s", user.pk, exc_info=True)
        return None


def _set_user_operations_cache(user: User, operations: OperationDict) -> None:
    key = keys.KEY_USER_OPERATIONS.format(user_id=user.pk)
    data = operation_codec.serialize_operations(operations)
    cache.set(key, data, keys.TTL_USER_DATA)


def _clear_user_operations(user_id: int) -> None:
    cache.delete(keys.KEY_USER_OPERATIONS.format(user_id=user_id))


def _get_user_cash_info_cache(user: User) -> tuple | None:
    key = keys.KEY_USER_CASH_INFO.format(user_id=user.pk)
    data = cache.get(key)
    return (data['income_cash'], data['cash_flow_list']) if data else None


def _set_user_cash_info_cache(user: User, income_cash: float, cash_flow_list: CashFlowList) -> None:
    cache.set(
        keys.KEY_USER_CASH_INFO.format(user_id=user.pk),
        {'income_cash': income_cash, 'cash_flow_list': cash_flow_list},
        keys.TTL_USER_DATA,
    )


def _clear_user_cash_info(user_id: int) -> None:
    cache.delete(keys.KEY_USER_CASH_INFO.format(user_id=user_id))


def _should_invalidate_calculated_cache(user_codes: Iterable[str]) -> bool:
    return any(
        refresh_policy.is_price_stale(market)
        for market in markets_in_codes(user_codes)
    )


def get_calculated_target(
    user: User,
    user_codes: Iterable[str] | None = None,
) -> CalculatedResult | None:
    codes = list(user_codes) if user_codes is not None else list(get_user_operations(user).keys())
    if (
        not (cached := cache.get(keys.KEY_CALCULATED_TARGET.format(user_id=user.pk)))
        or _should_invalidate_calculated_cache(codes)
    ):
        return None
    return cached


def set_calculated_target(
    user_id: int,
    result: CalculatedResult,
    user_codes: Iterable[str],
) -> None:
    markets = markets_in_codes(user_codes)
    ttl = (
        keys.TTL_CALCULATED_TARGET_TRADING
        if refresh_policy.any_market_in_trading_hours(markets)
        else keys.TTL_CALCULATED_TARGET
    )
    cache.set(keys.KEY_CALCULATED_TARGET.format(user_id=user_id), result, ttl)


def _clear_calculated_target(user_id: int) -> None:
    cache.delete(keys.KEY_CALCULATED_TARGET.format(user_id=user_id))


def clear_all_calculated_targets() -> None:
    deleted_count = Cache.delete_pattern("user:*:calculated_target")
    if deleted_count > 0:
        logger.info(f"[Redis] 价格更新，清除 {deleted_count} 个用户的计算结果缓存")


def get_nav_analysis(user_id: int) -> NavAnalysisResult | None:
    return cache.get(keys.KEY_NAV_ANALYSIS.format(user_id=user_id))


def set_nav_analysis(user_id: int, result: NavAnalysisResult) -> None:
    cache.set(
        keys.KEY_NAV_ANALYSIS.format(user_id=user_id),
        result,
        keys.TTL_NAV_ANALYSIS,
    )


def _clear_nav_analysis(user_id: int) -> None:
    cache.delete(keys.KEY_NAV_ANALYSIS.format(user_id=user_id))


def get_user_operations(user: User) -> OperationDict:
    if (cached := _get_user_operations_cache(user)) is not None:
        return cached
    operations = format_operations(
        Operation.objects.filter(user=user).select_related('stock_meta').order_by('date', 'sortOrder', 'id')
    )
    _set_user_operations_cache(user, operations)
    return operations


def get_user_cash_info(user: User) -> tuple[float, CashFlowList]:
    if (cached := _get_user_cash_info_cache(user)) is not None:
        return cached
    income_info = Info.objects.filter(user=user, info_type=Info.InfoType.INCOME_CASH).first()
    income_cash = float(income_info.value) if income_info else 0.0
    cash_flow_list: CashFlowList = [
        cast(
            CashFlowData,
            {'date': str(flow.transaction_date), 'amount': float(flow.amount)},
        )
        for flow in CashFlow.objects.filter(user=user).order_by('-transaction_date')
    ]
    _set_user_cash_info_cache(user, income_cash, cash_flow_list)
    return income_cash, cash_flow_list


def clear_user_cache(user_id: int) -> None:
    _clear_user_operations(user_id)
    _clear_user_cash_info(user_id)
    _clear_calculated_target(user_id)
    _clear_nav_analysis(user_id)


@receiver([post_save, post_delete], sender=Operation)
@receiver([post_save, post_delete], sender=CashFlow)
@receiver([post_save, post_delete], sender=Info)
def clear_user_cache_on_model_change(sender, instance, **kwargs) -> None:
    if (
        sender == Info and instance.info_type != Info.InfoType.INCOME_CASH
    ) or not instance.user_id:
        return
    clear_user_cache(instance.user_id)
    logger.info(f"[Redis] {sender.__name__} 变化，清除用户 {instance.user_id} 的缓存")
