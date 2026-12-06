"""单股操作账本：一次遍历计算持股、成本、摊薄等指标（双账本）。"""
import datetime
from dataclasses import dataclass

from backend.common.constants import OperationType
from backend.common.domain.operations import apply_operation_to_hold, dividend_multiplier
from backend.common.domain.settlement import (
    buy_cost_native,
    buy_outflow_cny,
    dividend_cash_cny,
    dividend_cash_native,
    sell_inflow_cny,
    sell_proceeds_native,
    trade_fee_cny,
)
from backend.models import Operation
from backend.common.thresholds import MIN_MONEY, MIN_QTY


@dataclass(frozen=True)
class SingleStockMetrics:
    current_hold_count: float
    yesterday_hold_count: float
    current_hold_cost: float
    current_overall_native: float
    current_overall_cny: float
    today_input_native: float
    today_input_cny: float
    total_fee_cny: float
    holding_duration: int

    def overall_cost_per_share(self) -> float:
        """累计投入(原币) / 当前持股；不持有时返回 0.0。"""
        if abs(self.current_hold_count) < MIN_QTY:
            return 0.0
        return self.current_overall_native / self.current_hold_count

    def offset_current_cny(self, price_now: float, fx: float = 1.0) -> float:
        """人民币浮动盈亏：(现价 - 持仓成本) × 持股数 × 汇率。"""
        return (price_now - self.current_hold_cost) * self.current_hold_count * fx

    def offset_current_ratio(self, price_now: float) -> float:
        """浮动盈亏率：(现价 - 持仓成本) / 持仓成本（原币口径）。"""
        if abs(self.current_hold_cost) < MIN_QTY:
            return 0.0
        return (price_now - self.current_hold_cost) / self.current_hold_cost

    def offset_total_cny(self, market_value_cny: float) -> float:
        """人民币累计盈亏：市值(CNY) - 累计投入净额(CNY)。"""
        return market_value_cny - self.current_overall_cny

    def offset_today_cny(
        self,
        market_value_cny: float,
        yesterday_value_cny: float,
        price_now: float = 0.0,
        fx: float = 1.0,
    ) -> float:
        """人民币今日总盈亏。"""
        if yesterday_value_cny < MIN_MONEY:
            return self.offset_current_cny(price_now, fx)
        return market_value_cny - yesterday_value_cny - self.today_input_cny


@dataclass
class _Ledger:
    current_hold_count: float = 0.0
    yesterday_hold_count: float = 0.0
    hold_total_pay_native: float = 0.0
    hold_total_count: float = 0.0
    current_overall_native: float = 0.0
    current_overall_cny: float = 0.0
    today_input_native: float = 0.0
    today_input_cny: float = 0.0
    total_fee_cny: float = 0.0
    holding_start_date: datetime.date | None = None
    holding_duration: int = 0


def _apply_buy(ledger: _Ledger, operation: Operation, is_today: bool) -> None:
    previous_hold_count = ledger.current_hold_count
    ledger.current_hold_count += operation.count
    cost_native = buy_cost_native(operation)
    cost_cny = buy_outflow_cny(operation)
    ledger.hold_total_pay_native += cost_native
    ledger.hold_total_count += operation.count
    ledger.current_overall_native += cost_native
    ledger.current_overall_cny += cost_cny
    if is_today:
        ledger.today_input_native += cost_native
        ledger.today_input_cny += cost_cny
    if previous_hold_count < 1 and ledger.current_hold_count >= 1:
        ledger.holding_start_date = operation.date


def _apply_sell(ledger: _Ledger, operation: Operation, is_today: bool) -> None:
    previous_hold_count = ledger.current_hold_count
    ledger.current_hold_count -= operation.count
    proceeds_native = sell_proceeds_native(operation)
    inflow_cny = sell_inflow_cny(operation)
    ledger.current_overall_native -= proceeds_native
    ledger.current_overall_cny -= inflow_cny
    if is_today:
        ledger.today_input_native -= proceeds_native
        ledger.today_input_cny -= inflow_cny
    if previous_hold_count >= 1 and ledger.current_hold_count < 1 and ledger.holding_start_date:
        ledger.holding_duration += (operation.date - ledger.holding_start_date).days
        ledger.holding_start_date = None
    if ledger.current_hold_count == 0:
        ledger.hold_total_pay_native = 0.0
        ledger.hold_total_count = 0.0


def _apply_dividend(ledger: _Ledger, operation: Operation, hkd_cny_rate: float) -> None:
    multiplier = dividend_multiplier(operation)
    ledger.hold_total_count += ledger.hold_total_count * multiplier
    ledger.current_overall_native -= dividend_cash_native(
        operation, ledger.current_hold_count, hkd_cny_rate
    )
    ledger.current_overall_cny -= dividend_cash_cny(operation, ledger.current_hold_count)
    ledger.current_hold_count = apply_operation_to_hold(ledger.current_hold_count, operation)


def compute_single_metrics(
    operations: list[Operation],
    hkd_cny_rate: float = 0.86,
) -> SingleStockMetrics:
    """一次遍历计算所有单股账本指标（原币展示账本 + 人民币资金账本）。"""
    today = datetime.date.today()
    ledger = _Ledger()
    for operation in operations:
        ledger.total_fee_cny += trade_fee_cny(operation)
        is_today = operation.date == today
        match operation.operationType:
            case OperationType.BUY:
                _apply_buy(ledger, operation, is_today)
            case OperationType.SELL:
                _apply_sell(ledger, operation, is_today)
            case OperationType.DIVIDEND:
                _apply_dividend(ledger, operation, hkd_cny_rate)
        if not is_today:
            ledger.yesterday_hold_count = ledger.current_hold_count

    if ledger.current_hold_count >= 1 and ledger.holding_start_date:
        ledger.holding_duration += (today - ledger.holding_start_date).days

    current_hold_cost = (
        ledger.hold_total_pay_native / ledger.hold_total_count
        if abs(ledger.hold_total_count) >= MIN_QTY
        else 0.0
    )
    return SingleStockMetrics(
        current_hold_count=ledger.current_hold_count,
        yesterday_hold_count=ledger.yesterday_hold_count,
        current_hold_cost=current_hold_cost,
        current_overall_native=ledger.current_overall_native,
        current_overall_cny=ledger.current_overall_cny,
        today_input_native=ledger.today_input_native,
        today_input_cny=ledger.today_input_cny,
        total_fee_cny=ledger.total_fee_cny,
        holding_duration=ledger.holding_duration,
    )
