"""净值展示摊入与区间指标（纯函数）"""
import math
from datetime import date, timedelta

from backend.common.thresholds import EPS
from backend.common.types import (
    DailyCloseByCode,
    NavAnalysisResult,
    NavDrawdownPeriod,
    NavMaxNavMarker,
    NavMetricsByRange,
    NavMetricsData,
    NavPointData,
    NavYearPnl,
)
from backend.services.calculation.nav.benchmarks import (
    align_benchmark_closes,
    benchmark_metas,
    empty_benchmark_closes,
)

_TRADING_DAYS_PER_YEAR = 242


def apply_income_cash_display(
    points: list[tuple[date, float]],
    income_cash: float,
    origin_cash: float,
) -> list[NavPointData]:
    """库内 nav + incomeCash 线性摊入 → navDisplay。"""
    if not (n := len(points)):
        return []
    denom = origin_cash if abs(origin_cash) > EPS else 1.0
    daily_adj = (income_cash / denom) / n if abs(income_cash) > EPS else 0.0
    return [
        {
            'date': d.isoformat(),
            'nav': nav,
            'navDisplay': nav + daily_adj * (i + 1),
            'benchmarks': empty_benchmark_closes(),
        }
        for i, (d, nav) in enumerate(points)
    ]


def _daily_returns(navs: list[float]) -> list[float]:
    return [
        navs[i] / prev - 1.0
        for i in range(1, len(navs))
        if abs(prev := navs[i - 1]) >= EPS
    ]


def _empty_metrics() -> NavMetricsData:
    return {
        'totalReturn': 0.0,
        'annualizedReturn': 0.0,
        'sharpeRatio': 0.0,
        'maxDrawdown': 0.0,
        'calmarRatio': 0.0,
        'maxNav': None,
        'drawdown': None,
    }


def _build_drawdown_period(
    points: list[NavPointData],
    navs: list[float],
    dd_peak_idx: int,
    trough_idx: int,
) -> NavDrawdownPeriod:
    peak_date = points[dd_peak_idx]['date']
    trough_date = points[trough_idx]['date']
    peak_nav = navs[dd_peak_idx]
    if (
        recovery_idx := next(
            (i for i in range(trough_idx + 1, len(navs)) if navs[i] >= peak_nav),
            None,
        )
    ) is not None:
        end_date = points[recovery_idx]['date']
        trough_d = date.fromisoformat(trough_date)
        recover_d = date.fromisoformat(end_date)
        return {
            'peakDate': peak_date,
            'troughDate': trough_date,
            'endDate': end_date,
            'recovered': True,
            'recoverDays': (recover_d - trough_d).days,
        }
    return {
        'peakDate': peak_date,
        'troughDate': trough_date,
        'endDate': points[-1]['date'],
        'recovered': False,
        'recoverDays': None,
    }


def _sharpe_ratio(returns: list[float]) -> float:
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    variance = sum((item - mean) ** 2 for item in returns) / (len(returns) - 1)
    std = math.sqrt(variance)
    if std <= EPS:
        return 0.0
    return (mean / std) * math.sqrt(_TRADING_DAYS_PER_YEAR)


def _max_drawdown(navs: list[float]) -> tuple[float, int, int]:
    running_peak = navs[0]
    running_peak_idx = 0
    max_drawdown = 0.0
    peak_idx = 0
    trough_idx = 0
    for index, value in enumerate(navs):
        if value > running_peak:
            running_peak = value
            running_peak_idx = index
        if running_peak <= 0:
            continue
        drawdown = value / running_peak - 1.0
        if drawdown < max_drawdown:
            max_drawdown = drawdown
            peak_idx = running_peak_idx
            trough_idx = index
    return max_drawdown, peak_idx, trough_idx


def compute_metrics(points: list[NavPointData]) -> NavMetricsData:
    """基于展示净值序列计算年化 / 夏普 / 最大回撤 / 卡玛（rf=0）及图表锚点。"""
    empty = _empty_metrics()
    if not points:
        return empty

    peak = max(points, key=lambda point: point['navDisplay'])
    max_nav: NavMaxNavMarker = {'date': peak['date'], 'display': peak['navDisplay']}
    empty['maxNav'] = max_nav
    if len(points) < 2:
        return empty

    navs = [point['navDisplay'] for point in points]
    start, end = navs[0], navs[-1]
    days = len(navs) - 1
    if start <= 0 or days <= 0:
        return empty

    total_return = end / start - 1.0
    annualized_return = (end / start) ** (_TRADING_DAYS_PER_YEAR / days) - 1.0
    max_drawdown, peak_idx, trough_idx = _max_drawdown(navs)
    if abs(max_drawdown) > EPS:
        calmar_ratio = annualized_return / abs(max_drawdown)
        drawdown: NavDrawdownPeriod | None = _build_drawdown_period(
            points, navs, peak_idx, trough_idx
        )
    else:
        calmar_ratio = 0.0
        drawdown = None

    return {
        'totalReturn': total_return,
        'annualizedReturn': annualized_return,
        'sharpeRatio': _sharpe_ratio(_daily_returns(navs)),
        'maxDrawdown': max_drawdown,
        'calmarRatio': calmar_ratio,
        'maxNav': max_nav,
        'drawdown': drawdown,
    }


def _point_date(point: NavPointData) -> date:
    return date.fromisoformat(point['date'])


def _slice_with_prev_close(
    points: list[NavPointData],
    window_start: date,
) -> list[NavPointData]:
    """以上一周期最后交易日收盘为起点，计入窗口首日涨跌。"""
    split = next(
        (i for i, p in enumerate(points) if _point_date(p) >= window_start),
        len(points),
    )
    if split == 0:
        return points
    return points[split - 1 :]


def _slice_by_range(points: list[NavPointData], range_key: str) -> list[NavPointData]:
    if not points or range_key == 'all':
        return points
    today = date.today()
    if range_key == 'ytd':
        window_start = date(today.year, 1, 1)
    elif range_key == 'oneYear':
        window_start = today - timedelta(days=365)
    else:
        return points
    return _slice_with_prev_close(points, window_start)


def compute_metrics_by_range(points: list[NavPointData]) -> NavMetricsByRange:
    """按 all / ytd / oneYear 切片计算指标。"""
    return {
        'all': compute_metrics(points),
        'ytd': compute_metrics(_slice_by_range(points, 'ytd')),
        'oneYear': compute_metrics(_slice_by_range(points, 'oneYear')),
    }


def compute_yearly_pnl(
    points: list[NavPointData],
    assets: list[float],
    flows_by_session: dict[date, float],
    income_cash: float,
    *,
    today: date | None = None,
) -> list[NavYearPnl]:
    """按自然年汇总净值法盈亏。

    起点为上一年最后交易日收盘；首年没有上一年时净值为 1、资产为 0。
    金额 = 期末资产 − 期初资产 − 期间净出入金 + 按交易日分摊的逆回购。
    比例 = 期末 navDisplay / 期初 navDisplay − 1。
    """
    if not points:
        return []
    if len(assets) != len(points):
        raise ValueError('assets 须与净值点一一对应')

    as_of = today or date.today()
    daily_income = income_cash / len(points)
    yearly: list[NavYearPnl] = []
    anchor_asset = 0.0
    anchor_nav = 1.0
    anchor_date: date | None = None
    index = 0
    while index < len(points):
        year = _point_date(points[index]).year
        end = index
        while end + 1 < len(points) and _point_date(points[end + 1]).year == year:
            end += 1
        end_date = _point_date(points[end])
        net_flow = sum(
            amount
            for day, amount in flows_by_session.items()
            if day <= end_date and (anchor_date is None or day > anchor_date)
        )
        end_nav = points[end]['navDisplay']
        return_ratio = end_nav / anchor_nav - 1.0 if anchor_nav > EPS else 0.0
        yearly.append({
            'year': year,
            'profit': assets[end] - anchor_asset - net_flow + daily_income * (end - index + 1),
            'returnRatio': return_ratio,
            'partial': year == as_of.year,
            'startNav': anchor_nav,
            'endNav': end_nav,
        })
        anchor_asset = assets[end]
        anchor_nav = end_nav
        anchor_date = end_date
        index = end + 1
    return yearly


def assemble_nav_analysis(
    db_points: list[tuple[date, float]],
    income_cash: float,
    origin_cash: float,
    *,
    assets: list[float],
    updated_at: str | None = None,
    benchmark_closes: DailyCloseByCode | None = None,
    flows_by_session: dict[date, float] | None = None,
) -> NavAnalysisResult:
    """组装 API / Redis 缓存 payload。"""
    points = apply_income_cash_display(db_points, income_cash, origin_cash)
    aligned = align_benchmark_closes(
        [_point_date(point) for point in points],
        benchmark_closes or {},
    )
    for point, closes in zip(points, aligned, strict=True):
        point['benchmarks'] = closes
    return {
        'points': points,
        'metrics': compute_metrics_by_range(points),
        'benchmarks': benchmark_metas(),
        'yearly': compute_yearly_pnl(
            points,
            assets,
            flows_by_session or {},
            income_cash,
        ),
        'incomeCash': income_cash,
        'originCash': origin_cash,
        'lastDate': points[-1]['date'] if points else None,
        'updatedAt': updated_at,
    }
