"""百度股市通估值数据（港股 TTM PE、PB）"""
from backend.common import logger
from backend.datasource.http_client import get_json

_BAIDU_URL = "https://gushitong.baidu.com/opendata"


def fetch_indicator(
    code: str,
    market: str,
    indicator: str,
    *,
    timeout: int = 10,
) -> float | None:
    """返回该指标最新一日的值；失败返回 None。"""
    params = {
        "openapi": "1",
        "dspName": "iphone",
        "tn": "tangram",
        "client": "app",
        "query": indicator,
        "code": code,
        "word": "",
        "resource_id": "51171",
        "market": market,
        "tag": indicator,
        "chart_select": "近一年",
        "industry_select": "",
        "skip_industry": "1",
        "finClientType": "pc",
    }
    try:
        body = (
            get_json(_BAIDU_URL, params=params, timeout=timeout)["Result"][0]["DisplayData"][
                "resultData"
            ]["tplData"]["result"]["chartInfo"][0]["body"]
        )
        return float(body[-1][1]) if body else None
    except Exception as e:
        logger.error(f"百度估值获取失败 {market}:{code} {indicator}: {e}")
        return None
