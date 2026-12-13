"""净值回放用的持仓成本（人民币成交额，不含佣金）"""
from datetime import date

from backend.common.constants import OperationType
from backend.common.domain.operations import apply_operation_to_hold
from backend.common.domain.settlement import trade_amount_cny
from backend.common.thresholds import MIN_QTY
from backend.common.types import OperationDict
from backend.common.utils import operation_sort_key
from backend.models import Operation


def apply_operation_to_cost(
    total_cost: float,
    hold_before: float,
    hold_after: float,
    operation: Operation,
) -> float:
    """买入累加成交额；卖出按剩余持股比例结转；送转不改变总成本。"""
    if abs(hold_after) < MIN_QTY:
        return 0.0
    match operation.operationType:
        case OperationType.BUY:
            return total_cost + trade_amount_cny(operation)
        case OperationType.SELL:
            if abs(hold_before) < MIN_QTY:
                return 0.0
            return total_cost * hold_after / hold_before
        case _:
            return total_cost


def apply_operation_to_costs(
    costs: dict[str, float],
    operation: Operation,
    hold_before: float,
    hold_after: float,
) -> None:
    code = operation.stock_meta.code
    next_cost = apply_operation_to_cost(
        costs.get(code, 0.0), hold_before, hold_after, operation
    )
    if abs(hold_after) < MIN_QTY:
        costs.pop(code, None)
    else:
        costs[code] = next_cost


def holding_costs_at(operation_list: OperationDict, target: date) -> dict[str, float]:
    """回放到 target 当日收盘后的持仓成本，供增量净值接着盯市。"""
    costs: dict[str, float] = {}
    holds: dict[str, float] = {}
    ops = sorted(
        (
            op
            for items in operation_list.values()
            for op in items
            if op.date <= target
        ),
        key=operation_sort_key,
    )
    for op in ops:
        code = op.stock_meta.code
        hold_before = holds.get(code, 0.0)
        hold_after = apply_operation_to_hold(hold_before, op)
        apply_operation_to_costs(costs, op, hold_before, hold_after)
        if abs(hold_after) < MIN_QTY:
            holds.pop(code, None)
        else:
            holds[code] = hold_after
    return costs
