"""净值回放：未上市持仓按成本盯市，上市后改按收盘价。"""
from datetime import date

from backend.services.calculation.nav.series import NavReplayRequest, compute_nav_rows
from tests.helpers import make_meta, make_op

SESSIONS = [
    date(2023, 8, 3),
    date(2023, 8, 4),
    date(2023, 8, 7),
    date(2023, 8, 8),
]


def _stamp(ops):
    for index, op in enumerate(ops, start=1):
        op.pk = index
    return ops


def _rows(**kwargs):
    request = NavReplayRequest(
        cash_flow_list=[{"date": "2023-08-03", "amount": 100_000.0}],
        sessions=SESSIONS,
        prices=kwargs.pop("prices", {}),
        **kwargs,
    )
    return {row.date: row for row in compute_nav_rows(request)}


def test_unlisted_ipo_marks_at_trade_amount_until_first_close():
    meta = make_meta("sh688347", name="华虹公司", stock_type="SH688")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 4), price="52", count=500, fee="10"),
    ])
    rows = _rows(
        operation_list={"sh688347": ops},
        prices={"sh688347": {date(2023, 8, 7): 53.06, date(2023, 8, 8): 53.39}},
    )

    assert rows[date(2023, 8, 4)].cash == 73_990.0
    assert rows[date(2023, 8, 4)].asset == 99_990.0
    assert rows[date(2023, 8, 4)].nav == 0.9999
    assert rows[date(2023, 8, 7)].asset == 73_990.0 + 500 * 53.06
    assert rows[date(2023, 8, 8)].asset == 73_990.0 + 500 * 53.39


def test_unlisted_convertible_marks_at_allotment_cost():
    meta = make_meta("sz127089", name="晶澳转债", stock_type="CONV")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 3), price="100", count=10, fee="0"),
        make_op(
            meta,
            op_date=date(2023, 8, 4),
            op_type="SELL",
            price="116.965",
            count=10,
            fee="1.17",
        ),
    ])
    rows = _rows(
        operation_list={"sz127089": ops},
        prices={"sz127089": {date(2023, 8, 4): 116.71}},
    )

    assert rows[date(2023, 8, 3)].asset == 100_000.0
    assert rows[date(2023, 8, 3)].cash == 99_000.0
    assert rows[date(2023, 8, 4)].cash == 99_000.0 + 1169.65 - 1.17
    assert rows[date(2023, 8, 4)].asset == rows[date(2023, 8, 4)].cash


def test_listed_holding_keeps_last_close_when_day_price_missing():
    meta = make_meta("sh600519", name="贵州茅台", stock_type="SH60")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 3), price="10", count=100, fee="0"),
    ])
    rows = _rows(
        operation_list={"sh600519": ops},
        prices={"sh600519": {date(2023, 8, 3): 12.0, date(2023, 8, 7): 12.5}},
    )

    assert rows[date(2023, 8, 3)].asset == 99_000.0 + 1_200.0
    assert rows[date(2023, 8, 4)].asset == 99_000.0 + 1_200.0
    assert rows[date(2023, 8, 7)].asset == 99_000.0 + 1_250.0


def test_beijing_holding_without_close_still_marks_zero():
    meta = make_meta("bj832110", name="雷特科技", stock_type="BJ")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 3), price="20", count=200, fee="0"),
    ])
    rows = _rows(operation_list={"bj832110": ops}, prices={})

    assert rows[date(2023, 8, 3)].cash == 96_000.0
    assert rows[date(2023, 8, 3)].asset == 96_000.0


def test_partial_sell_before_listing_scales_remaining_cost():
    meta = make_meta("sh688347", name="华虹公司", stock_type="SH688")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 4), price="52", count=500, fee="0"),
        make_op(
            meta,
            op_date=date(2023, 8, 4),
            op_type="SELL",
            price="52",
            count=200,
            fee="0",
            sort_order=1,
        ),
    ])
    rows = _rows(operation_list={"sh688347": ops}, prices={})

    assert rows[date(2023, 8, 4)].cash == 100_000.0 - 26_000.0 + 10_400.0
    assert rows[date(2023, 8, 4)].asset == 100_000.0 - 26_000.0 + 10_400.0 + 15_600.0


def test_incremental_replay_restores_unlisted_cost_from_prior_buys():
    meta = make_meta("sh688347", name="华虹公司", stock_type="SH688")
    ops = _stamp([
        make_op(meta, op_date=date(2023, 8, 4), price="52", count=500, fee="0"),
    ])
    rows = compute_nav_rows(NavReplayRequest(
        operation_list={"sh688347": ops},
        cash_flow_list=[],
        sessions=[date(2023, 8, 7), date(2023, 8, 8)],
        prices={"sh688347": {date(2023, 8, 8): 53.39}},
        event_cutoff=date(2023, 8, 4),
        start_nav=0.9999,
        start_units=100_000.0,
        start_cash=74_000.0,
        start_holdings={"sh688347": 500.0},
    ))
    by_date = {row.date: row for row in rows}

    assert by_date[date(2023, 8, 7)].asset == 74_000.0 + 26_000.0
    assert by_date[date(2023, 8, 8)].asset == 74_000.0 + 500 * 53.39


def test_hk_unlisted_marks_at_cny_amount():
    meta = make_meta("hk00700", name="腾讯", stock_type="HK")
    ops = _stamp([
        make_op(
            meta,
            op_date=date(2023, 8, 4),
            price="300",
            count=100,
            fee="10",
            amount="25800",
        ),
    ])
    rows = _rows(
        operation_list={"hk00700": ops},
        prices={},
        hkd_cny_rates={date(2023, 8, 4): 0.86},
    )

    assert rows[date(2023, 8, 4)].cash == 100_000.0 - 25_800.0 - 10.0
    assert rows[date(2023, 8, 4)].asset == 100_000.0 - 10.0
