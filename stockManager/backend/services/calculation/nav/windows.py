"""净值取价持仓窗口（纯计算）"""
from datetime import date
from itertools import accumulate, pairwise

from backend.common.domain.operations import apply_operation_to_hold
from backend.common.thresholds import MIN_QTY
from backend.common.types import DateRangeList, HoldingWindows, OperationDict
from backend.common.utils import operation_sort_key
from backend.models import Operation
from backend.services.calculation.holdings.stock_hold import StockHold


def holdings_at(operation_list: OperationDict, target: date) -> dict[str, float]:
    return {
        code: hold
        for code, ops in operation_list.items()
        if abs(
            hold := StockHold.calculate_hold_count_at_date(sorted(ops, key=operation_sort_key), target)
        ) >= MIN_QTY
    }


def _windows_for_ops(ops: list[Operation], end: date) -> DateRangeList:
    ops = sorted((op for op in ops if op.date <= end), key=operation_sort_key)
    held = [
        abs(hold) >= MIN_QTY
        for hold in accumulate(ops, lambda hold, op: apply_operation_to_hold(hold, op), initial=0.0)
    ]
    windows: DateRangeList = []
    start: date | None = None
    for (was_held, now_held), op in zip(pairwise(held), ops, strict=True):
        if now_held and not was_held:
            start = op.date
        elif was_held and not now_held and start is not None:
            windows.append((start, op.date))
            start = None
    if held[-1] and start is not None:
        windows.append((start, end))
    return windows


def holding_windows(operation_list: OperationDict, end: date) -> HoldingWindows:
    """按交易回放得到每只股票的持仓区间 [start, end]（可多段）。"""
    return {
        code: wins
        for code, ops in operation_list.items()
        if (wins := _windows_for_ops(ops, end))
    }


def clip_windows_to_range(
    windows: HoldingWindows,
    range_start: date,
    end: date,
    *,
    seed_date: date | None = None,
) -> HoldingWindows:
    """截取与 [range_start, end] 有交集的窗口；增量时用 seed_date 预取昨收。"""

    def clip(wins: DateRangeList) -> DateRangeList:
        clipped: DateRangeList = []
        for start, stop in wins:
            cs, ce = max(start, range_start), min(stop, end)
            if seed_date is not None and start <= seed_date <= stop:
                cs = min(cs, seed_date)
            if cs <= ce:
                clipped.append((cs, ce))
        return clipped

    return {code: clipped for code, wins in windows.items() if (clipped := clip(wins))}
