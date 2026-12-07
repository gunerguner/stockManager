from datetime import date

from backend.services.calculation.nav.events import cash_flows_on_sessions
from backend.services.calculation.nav.metrics import (
    apply_income_cash_display,
    compute_metrics,
    compute_yearly_pnl,
)


def test_empty_points_yield_empty_display_and_zero_metrics():
    assert apply_income_cash_display([], 10.0, 100.0) == []
    metrics = compute_metrics([])
    assert metrics["totalReturn"] == 0.0
    assert metrics["annualizedReturn"] == 0.0
    assert metrics["maxDrawdown"] == 0.0
    assert metrics["winRate"] == 0.0
    assert metrics["winDays"] == 0
    assert metrics["tradingDays"] == 0
    assert metrics["maxNav"] is None
    assert metrics["drawdown"] is None


def test_income_cash_is_linearly_spread_into_nav_display():
    points = [
        (date(2024, 1, 1), 1.0),
        (date(2024, 1, 2), 1.1),
        (date(2024, 1, 3), 1.2),
        (date(2024, 1, 4), 1.3),
    ]
    displayed = apply_income_cash_display(points, income_cash=100.0, origin_cash=100.0)
    daily_adj = 0.25
    assert displayed[0]["nav"] == 1.0
    assert displayed[0]["navDisplay"] == 1.0 + daily_adj
    assert displayed[3]["navDisplay"] == 1.3 + daily_adj * 4
    assert displayed[0]["date"] == "2024-01-01"


def test_max_drawdown_from_peak_to_trough():
    points = apply_income_cash_display(
        [
            (date(2024, 1, 1), 1.0),
            (date(2024, 1, 2), 1.1),
            (date(2024, 1, 3), 0.88),
            (date(2024, 1, 4), 1.12),
        ],
        income_cash=0.0,
        origin_cash=1000.0,
    )
    metrics = compute_metrics(points)
    max_nav = metrics["maxNav"]
    drawdown = metrics["drawdown"]
    assert metrics["totalReturn"] == 1.12 / 1.0 - 1.0
    assert metrics["maxDrawdown"] == 0.88 / 1.1 - 1.0
    assert max_nav is not None
    assert drawdown is not None
    assert max_nav["date"] == "2024-01-04"
    assert drawdown["peakDate"] == "2024-01-02"
    assert drawdown["troughDate"] == "2024-01-03"
    assert drawdown["recovered"] is True
    assert metrics["winDays"] == 2
    assert metrics["tradingDays"] == 3
    assert metrics["winRate"] == 2 / 3


def test_win_rate_ignores_flat_days():
    points = apply_income_cash_display(
        [
            (date(2024, 1, 1), 1.0),
            (date(2024, 1, 2), 1.1),
            (date(2024, 1, 3), 1.1),
            (date(2024, 1, 4), 1.0),
        ],
        income_cash=0.0,
        origin_cash=1000.0,
    )
    metrics = compute_metrics(points)
    assert metrics["winDays"] == 1
    assert metrics["tradingDays"] == 3
    assert metrics["winRate"] == 1 / 3


def test_cash_flows_roll_onto_next_session():
    sessions = [date(2024, 12, 31), date(2025, 1, 2)]
    flows = cash_flows_on_sessions(
        [{'date': '2025-01-01', 'amount': 500.0}],
        sessions,
    )
    assert flows == {date(2025, 1, 2): 500.0}


def test_yearly_pnl_starts_from_unit_nav_and_excludes_cross_year_flows():
    points = apply_income_cash_display(
        [
            (date(2024, 12, 31), 1.1),
            (date(2025, 6, 2), 1.21),
        ],
        income_cash=0.0,
        origin_cash=10000.0,
    )
    yearly = compute_yearly_pnl(
        points,
        [11000.0, 24200.0],
        {
            date(2024, 12, 31): 10000.0,
            date(2025, 1, 2): 11000.0,
        },
        0.0,
        today=date(2025, 6, 2),
    )
    assert yearly[0]['year'] == 2024
    assert yearly[0]['startNav'] == 1.0
    assert yearly[0]['endNav'] == 1.1
    assert yearly[1]['startNav'] == 1.1
    assert yearly[1]['endNav'] == 1.21
    assert yearly[0]['profit'] == 1000.0
    assert abs(yearly[0]['returnRatio'] - 0.1) < 1e-9
    assert yearly[0]['partial'] is False
    assert yearly[1]['year'] == 2025
    assert yearly[1]['profit'] == 2200.0
    assert abs(yearly[1]['returnRatio'] - 0.1) < 1e-9
    assert yearly[1]['partial'] is True
    assert sum(item['profit'] for item in yearly) == 24200.0 - 21000.0


def test_yearly_pnl_spreads_income_cash_by_trading_days():
    points = apply_income_cash_display(
        [
            (date(2024, 12, 31), 1.0),
            (date(2025, 1, 2), 1.0),
        ],
        income_cash=100.0,
        origin_cash=10000.0,
    )
    yearly = compute_yearly_pnl(
        points,
        [10000.0, 10000.0],
        {date(2024, 12, 31): 10000.0},
        100.0,
        today=date(2026, 1, 1),
    )
    assert yearly[0]['profit'] == 50.0
    assert yearly[1]['profit'] == 50.0
    assert abs(yearly[0]['returnRatio'] - (points[0]['navDisplay'] / 1.0 - 1.0)) < 1e-12
    assert abs(yearly[1]['returnRatio'] - (points[1]['navDisplay'] / points[0]['navDisplay'] - 1.0)) < 1e-12
    assert yearly[1]['partial'] is False


def test_year_metrics_follow_the_chart_window():
    points = apply_income_cash_display(
        [
            (date(2024, 12, 31), 1.0),
            (date(2025, 1, 2), 1.1),
            (date(2025, 6, 2), 1.21),
            (date(2026, 1, 5), 1.3),
        ],
        income_cash=0.0,
        origin_cash=10000.0,
    )
    yearly = compute_yearly_pnl(
        points,
        [10000.0, 11000.0, 12100.0, 13000.0],
        {},
        0.0,
        today=date(2026, 6, 1),
    )
    first = yearly[0]['metrics']
    assert first['totalReturn'] == 0.0
    assert first['winRate'] == 0.0
    assert first['winDays'] == 0
    assert first['tradingDays'] == 0

    year_2025 = yearly[1]
    window = compute_metrics(points[0:3])
    assert year_2025['metrics'] == window
    assert year_2025['metrics']['totalReturn'] == year_2025['returnRatio']
    assert year_2025['metrics']['tradingDays'] == 2

    year_2026 = yearly[2]
    assert year_2026['metrics'] == compute_metrics(points[2:])
    assert year_2026['metrics']['totalReturn'] == year_2026['returnRatio']
    assert year_2026['metrics']['tradingDays'] == 1
