"""组合基金份额法日净值序列回放（纯计算，不含 incomeCash / 无 I/O）"""
from dataclasses import dataclass, field
from datetime import date
from typing import NamedTuple

from backend.common import logger
from backend.common.domain.market import is_hk_code
from backend.common.domain.operations import apply_operation_to_hold, operation_cash_delta_cny
from backend.common.types import CashFlowList, DailyCloseByCode, DailyFxSeries, OperationDict
from backend.models import Operation
from backend.common.thresholds import EPS, MIN_MONEY, MIN_QTY
from backend.services.calculation.nav.costs import (
    apply_operation_to_costs,
    holding_costs_at,
)
from backend.services.calculation.nav.events import (
    _align_events_to_sessions,
    group_cash_flows,
    group_operations,
)


class NavDayRow(NamedTuple):
    date: date
    nav: float
    units: float
    asset: float
    cash: float


def _apply_cash_flow(
    amount: float,
    *,
    nav: float,
    units: float,
    cash: float,
) -> tuple[float, float, float]:
    """按当前净值申购/赎回；首笔入金时 nav 视为 1。"""
    if abs(amount) < MIN_MONEY:
        return nav, units, cash

    if amount > 0:
        price = nav if units > EPS else 1.0
        if price <= 0:
            price = 1.0
        units += amount / price
        cash += amount
        if units > EPS and nav <= 0:
            nav = 1.0
        return nav, units, cash

    withdraw = abs(amount)
    price = nav if nav > 0 else 1.0
    if units > EPS:
        redeem = min(withdraw / price, units)
        units -= redeem
    cash -= withdraw
    return nav, units, cash


def _apply_operation_cash_and_hold(
    holdings: dict[str, float],
    cash: float,
    operation: Operation,
) -> float:
    code = operation.stock_meta.code
    hold = holdings.get(code, 0.0)
    cash += operation_cash_delta_cny(operation, hold)
    if abs(new_hold := apply_operation_to_hold(hold, operation)) < MIN_QTY:
        holdings.pop(code, None)
    else:
        holdings[code] = new_hold
    return cash


def _cost_mark_value(code: str, costs: dict[str, float]) -> float | None:
    """北交所以外、尚未出现过收盘价的持仓，按成交额盯市。"""
    if code.startswith("bj"):
        return None
    if (cost := costs.get(code)) is None or cost <= 0:
        return None
    return cost


def _mark_to_market(
    holdings: dict[str, float],
    prices: DailyCloseByCode,
    last_closes: dict[str, float],
    costs: dict[str, float],
    day: date,
    last_fx: float | None,
    missing_logged: set[str] | None = None,
) -> float:
    mv = 0.0
    for code, hold in holdings.items():
        if abs(hold) < MIN_QTY:
            continue
        if (px := prices.get(code, {}).get(day)) is None or px <= 0:
            px = last_closes.get(code)
        if px is None or px <= 0:
            if (cost_mv := _cost_mark_value(code, costs)) is not None:
                mv += cost_mv
                continue
            if missing_logged is not None and code not in missing_logged:
                missing_logged.add(code)
                logger.warning(
                    f"[nav] 持仓 {code} 无可用收盘价（首次见于 {day}），市值按 0"
                )
            continue
        last_closes[code] = px
        if is_hk_code(code):
            if last_fx is None or last_fx <= 0:
                raise ValueError(f"港股 {code} 在 {day} 无可用历史 HKD/CNY 汇率")
            fx = last_fx
        else:
            fx = 1.0
        mv += hold * px * fx
    return mv


def _seed_marks(
    sessions: list[date],
    prices: DailyCloseByCode,
    hkd_cny_rates: DailyFxSeries,
) -> tuple[dict[str, float], float | None]:
    """用区间起点之前（或起点当日）的收盘和汇率给回放热身。"""
    last_closes: dict[str, float] = {}
    last_fx: float | None = None
    for code, series in prices.items():
        if not series:
            continue
        if sessions and (before := [day for day in series if day < sessions[0]]):
            last_closes[code] = series[max(before)]
        elif sessions and sessions[0] in series:
            last_closes[code] = series[sessions[0]]
    if sessions and hkd_cny_rates:
        if before_fx := [day for day, rate in hkd_cny_rates.items() if day < sessions[0] and rate > 0]:
            last_fx = hkd_cny_rates[max(before_fx)]
        elif (rate := hkd_cny_rates.get(sessions[0])) is not None and rate > 0:
            last_fx = rate
    return last_closes, last_fx


def _compute_nav_series(
    *,
    sessions: list[date],
    operations_by_date: dict[date, list[Operation]],
    flows_by_date: dict[date, list[float]],
    prices: DailyCloseByCode,
    hkd_cny_rates: DailyFxSeries,
    start_nav: float = 1.0,
    start_units: float = 0.0,
    start_cash: float = 0.0,
    start_holdings: dict[str, float] | None = None,
    start_costs: dict[str, float] | None = None,
) -> list[NavDayRow]:
    """对给定交易日序列回放净值。"""
    nav = start_nav if start_nav > 0 else 1.0
    units = start_units
    cash = start_cash
    holdings: dict[str, float] = dict(start_holdings or {})
    costs: dict[str, float] = dict(start_costs or {})
    last_closes, last_fx = _seed_marks(sessions, prices, hkd_cny_rates)
    missing_logged: set[str] = set()

    rows: list[NavDayRow] = []
    for day in sessions:
        if (rate := hkd_cny_rates.get(day)) is not None and rate > 0:
            last_fx = rate

        for amount in flows_by_date.get(day, []):
            nav, units, cash = _apply_cash_flow(
                amount, nav=nav, units=units, cash=cash
            )

        for operation in operations_by_date.get(day, []):
            code = operation.stock_meta.code
            hold_before = holdings.get(code, 0.0)
            cash = _apply_operation_cash_and_hold(holdings, cash, operation)
            apply_operation_to_costs(
                costs, operation, hold_before, holdings.get(code, 0.0)
            )

        mv = _mark_to_market(
            holdings, prices, last_closes, costs, day, last_fx, missing_logged
        )
        asset = cash + mv

        if units > EPS:
            nav = asset / units
        elif asset > MIN_MONEY:
            units = asset
            nav = 1.0
        else:
            nav = nav if nav > 0 else 1.0

        rows.append(NavDayRow(date=day, nav=nav, units=units, asset=asset, cash=cash))

    return rows


@dataclass
class NavReplayRequest:
    operation_list: OperationDict
    cash_flow_list: CashFlowList
    sessions: list[date]
    prices: DailyCloseByCode
    hkd_cny_rates: DailyFxSeries = field(default_factory=dict)
    event_cutoff: date | None = None
    start_nav: float = 1.0
    start_units: float = 0.0
    start_cash: float = 0.0
    start_holdings: dict[str, float] = field(default_factory=dict)


def compute_nav_rows(request: NavReplayRequest) -> list[NavDayRow]:
    """给定交易日与收盘价，回放净值序列（无 I/O）。"""
    _all_ops, ops_by_date = group_operations(request.operation_list)
    flows_by_date = group_cash_flows(request.cash_flow_list)
    cutoff = request.event_cutoff

    def _after[T](by_date: dict[date, T]) -> dict[date, T]:
        if cutoff is None:
            return by_date
        return {day: value for day, value in by_date.items() if day > cutoff}

    return _compute_nav_series(
        sessions=request.sessions,
        operations_by_date=_align_events_to_sessions(_after(ops_by_date), request.sessions),
        flows_by_date=_align_events_to_sessions(_after(flows_by_date), request.sessions),
        prices=request.prices,
        hkd_cny_rates=request.hkd_cny_rates,
        start_nav=request.start_nav,
        start_units=request.start_units,
        start_cash=request.start_cash,
        start_holdings=request.start_holdings,
        start_costs=(
            holding_costs_at(request.operation_list, cutoff)
            if cutoff is not None
            else {}
        ),
    )
