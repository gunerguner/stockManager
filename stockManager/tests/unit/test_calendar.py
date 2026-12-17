"""交易日历在已发布末日附近的查询不得越界。"""
from datetime import date, datetime, timedelta

from backend.common.domain.calendar import TZ_SHANGHAI, TradingCalendar


def _last_cn_session() -> date:
    return TradingCalendar.get_calendar().last_session.date()


def test_next_session_clamps_lookahead_past_calendar_end():
    last = _last_cn_session()
    probe = last - timedelta(days=17)
    nxt = TradingCalendar.next_session(probe)
    assert nxt is not None
    assert probe < nxt <= last


def test_next_session_on_last_session_returns_none():
    assert TradingCalendar.next_session(_last_cn_session()) is None


def test_sessions_between_stops_at_calendar_end():
    last = _last_cn_session()
    assert TradingCalendar.sessions_between(last, last + timedelta(days=30)) == [last]


def test_day_after_calendar_end_is_not_a_trading_day():
    last = _last_cn_session()
    assert TradingCalendar.is_trading_day(last) is True
    assert TradingCalendar.is_trading_day(last + timedelta(days=1)) is False


def test_latest_closed_session_after_calendar_end_is_last_session():
    last = _last_cn_session()
    as_of = datetime(
        last.year, last.month, last.day, 10, 0, tzinfo=TZ_SHANGHAI,
    ) + timedelta(days=10)
    assert TradingCalendar.latest_closed_session(as_of) == last
