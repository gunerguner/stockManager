# 接口性能调研报告

> 调研日期：2026-12-10（交易时段 09:48 实测，即最差路径）
> 调研方式：DB 副本（`/tmp/perf_db.sqlite3`）+ 独立 Redis db15 跑真实请求，未触碰真实数据与缓存。
> 数据规模：831 条操作 / 156 只股票 / 18 条关注 / 3585 个净值点 / 43130 条日收盘价。

## 一、实测数据

| 接口 | 交易时段 | 非交易时段（缓存命中） |
|---|---|---|
| `GET /api/stocks` | **250~270ms**（每次都回源） | 7ms |
| `GET /api/operations` | 10~21ms | 7ms |
| `GET /api/watchlist` | 冷 **1857ms** / 热 190ms | — |
| `GET /api/nav` | 冷 42ms / 热 10ms | — |
| `POST /api/nav/refresh` | 增量 **868ms** / 全量 **3687ms** | — |
| `POST /api/dividend` | **2578ms** | — |

响应体体积（本地开发无 gzip；Docker 部署 nginx 已开启 gzip）：

| 接口 | 原始 | gzip 后 |
|---|---|---|
| `/api/stocks` | 80KB | 10KB |
| `/api/operations` | 122KB | 8.8KB |
| `/api/nav` | **434KB** | 100KB |
| `/api/watchlist` | 11.6KB | 3.5KB |

**结论：数据库与 Python 计算都不是瓶颈。**

- 每请求 SQL 仅 3~7 条，无 N+1；
- 156 只股票全量重算（账本 + XIRR）仅 8ms；
- 净值回放、指标计算均为纯内存 O(n) 遍历。

瓶颈在**外部行情 HTTP 调用**与**缓存失效策略**。

## 二、根因：交易时段缓存被整体旁路

三个环节叠加，导致交易时段每次刷新都付全量外部 HTTP：

1. **实时价**：[prices.py](stockManager/backend/services/cache/market/prices.py) `_get_cached_prices` 在 `should_refresh_market()` 为真时 `_evict_market_prices()` 清掉整个市场的价格缓存并全量回源——交易时段内每次请求都触发。
2. **计算结果**：[store.py](stockManager/backend/services/cache/user/store.py) `set_calculated_target` 在交易时段直接不写缓存，`get_calculated_target` 必 miss。
3. **汇率**：[fx.py](stockManager/backend/services/cache/market/fx.py) `get_hkd_cny_rate` 交易时段跳过缓存直接回源。

于是**每次刷新固定付 3 次外部 HTTP（且串行）**：

| 外部调用 | 耗时 | 来源 |
|---|---|---|
| A 股行情（easyquotation tencent） | 83~115ms | [realtimePrice.py](stockManager/backend/services/cache/market/prices.py) |
| 港股行情（sqt.gtimg.cn） | 84~87ms | 同上，与 A 股**串行** |
| 新浪汇率（fx_shkdcny） | 33~125ms | [exchangeRate.py](stockManager/backend/datasource/exchangeRate.py) |

合计约 200~250ms，占 `/api/stocks` 全部耗时的 **85%+**。用户连点刷新 = N 次全量回源（实测 5 并发 430ms，无击穿保护）。

### 其他接口的耗时构成

- **关注列表冷启动 1857ms**：[valuation.py](stockManager/backend/services/cache/market/valuation.py) 每只股票发 2 次百度请求（PE/PB 各一次），13 只 = 26 次请求，8 并发仍需 1146ms；历史高（gtimg 周线）再 344ms。
- **净值增量刷新 868ms / 全量 3687ms**：耗时在 [daily_price.py](stockManager/backend/services/data_sync/daily_price.py) 按代码分块补拉（300 天一块 + 重试 sleep 0.4s×2 轮）。
- **除权除息 2578ms**：[dividend.py](stockManager/backend/services/app/dividend.py) 逐只持仓**串行**调 baostock。

## 三、优化建议（按收益/成本排序）

### 后端

| # | 建议 | 预期收益 | 涉及文件 |
|---|---|---|---|
| 1 | 实时价加短 TTL（3~10s）+ stale-while-revalidate，替代交易时段整体清空 | `/api/stocks` 260ms → ~20ms | `services/cache/market/prices.py`、`services/cache/refresh.py` |
| 2 | CN/HK 行情并行回源（ThreadPoolExecutor）；汇率同样加短 TTL | 回源 170ms → ~90ms；汇率归零 | `datasource/realtimePrice.py`、`services/cache/market/fx.py` |
| 3 | 估值并发度提升 + 百度 PE/PB 合并请求（或登录后/定时预热关注列表） | 冷启动 1857ms 显著下降 | `services/cache/market/valuation.py`、`hist_high.py` |
| 4 | `/api/nav/refresh` 直接返回 payload，省掉前端二次拉取 434KB | 净值刷新总时长少一轮 RTT + 434KB 传输 | `services/app/integrate.py`、`views/stock.py` |
| 5 | 日 K 补拉加大并发/放宽 chunk（300 天 → 更大） | 全量刷新 3.7s 下降 | `services/data_sync/daily_price.py` |
| 6 | 除权除息按持仓并发拉 baostock | 2578ms → 数百 ms | `services/app/dividend.py` |
| 7 | 小项：`sync_names_from_realtime` 每请求 1 条 SQL（2~3ms）可入缓存；本地开发建议开 gzip；gunicorn sync worker（2~4 个）在外部 HTTP 期间被占满，可考虑 gthread | 边际改善 | `services/cache/market/meta.py`、`docker/gunicorn.docker.conf.py` |

### 前端

| # | 建议 | 说明 | 涉及文件 |
|---|---|---|---|
| 1 | `/api/operations`（122KB）按需拉取 | 它只在改交易时才变，现在每次刷新都和 `/api/stocks` 一起全量拉；可改为打开交易明细弹窗时按需拉取 | `models/stocks.ts`、`services/api.ts` |
| 2 | 刷新按钮加防抖 / in-flight 去重 | 连点会叠加多个全量回源请求 | `pages/StockList/components/StockListToolbar.tsx`、`models/stocks.ts` |
| 3 | 持仓表渲染优化 | 156 行 × 8 列几乎每格包 Tooltip、无虚拟滚动、刷新整表重渲染，是「点了刷新等一下才出结果」的客户端来源之一 | `pages/StockList/components/HoldingsList.tsx` |
| 4 | 利用 SWR / `useRequest` 缓存能力 | 页面切换回来时可用旧数据先渲染、后台静默刷新 | `hooks/useStocks.ts` 等 |

## 四、优先级建议

第一优先做 **后端 #1 + #2**（实时价短 TTL + 并行回源）：改动集中在两个文件，能覆盖绝大部分「刷新耗时」的体感，`/api/stocks` 可从 ~260ms 降到 ~20ms（缓存有效期内）。

其次是前端 #1、#2 与后端 #3（关注列表冷启动），均为局部改动。
