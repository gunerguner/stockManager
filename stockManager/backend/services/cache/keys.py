"""缓存逻辑 key 与 TTL 常量"""

KEY_USER_OPERATIONS = "user:{user_id}:operations"
KEY_USER_CASH_INFO = "user:{user_id}:cash_info"
KEY_CALCULATED_TARGET = "user:{user_id}:calculated_target"
KEY_NAV_ANALYSIS = "user:{user_id}:nav_analysis:v5"
KEY_STOCK_META_ALL = "stock:meta:all"
KEY_STOCK_PRICE = "stock:price:{code}"
KEY_STOCK_PRICE_TIMESTAMP = "stock:price:timestamp:{market}"
KEY_STOCK_NAME_SYNC_MARK = "stock:name:sync:mark"
KEY_FX_HKD_CNY = "fx:hkd_cny"
KEY_USER_WATCHLIST = "user:{user_id}:watchlist"
KEY_VALUATION = "stock:valuation:{code}"
KEY_HIST_HIGH = "stock:hist_high:{code}"

TTL_DAY = 86400
TTL_USER_DATA = 36000
TTL_CALCULATED_TARGET = TTL_DAY
TTL_NAV_ANALYSIS = TTL_DAY
TTL_STOCK_META = TTL_DAY
TTL_STOCK_PRICE = TTL_DAY
TTL_STOCK_NAME_SYNC = TTL_DAY
TTL_FX = TTL_DAY
# 交易时段内行情/计算结果的秒级新鲜窗口；TTL 只作兜底，新鲜度由 is_price_stale 判定
PRICES_FRESH_SECONDS = 5
TTL_CALCULATED_TARGET_TRADING = PRICES_FRESH_SECONDS
TTL_FX_FRESH = 300
# 基本面慢变；watchlist PE/PB 展示仍用 realtime 现价 / epsTtm(bvps) 现算
TTL_VALUATION = 7 * TTL_DAY
# 6 年周线最高；仅创新高或除权时变化
TTL_HIST_HIGH = 30 * TTL_DAY
