// @ts-ignore
/* eslint-disable */

declare namespace API {

  // 基础响应结构
  type BaseResult = {
    status: number;
    message?: string;
  };

  /** 带 data 载荷的通用响应 */
  type ApiResult<T> = BaseResult & {
    data?: T;
  };

  type UserResult = BaseResult & {
    info?: CurrentUser;
  };

  type CurrentUser = {
    name: string;
    avatar?: string;
    username?: string;
    access?: string;
  };

  type LoginResult = BaseResult & {
    currentAuthority?: string;
  };

  type LoginParams = {
    username: string;
    password: string;
    autoLogin?: boolean;
  };

  type OperationsResult = ApiResult<Record<string, Operation[]>>;

  type StockResult = ApiResult<StockData>;

  type StockData = {
    stocks: Stock[];
    overall: Overall;
    markets?: MarketsMetadata;
  };

  type MarketStatus = {
    inTradingHours: boolean;
    priceUpdatedAt?: string | null;
  };

  type MarketsMetadata = {
    cn?: MarketStatus;
    hk?: MarketStatus;
  };

  type Overall = {
    offsetCurrent: number;
    offsetTotal: number;
    totalValue: number;
    offsetToday: number;
    totalCash: number;
    incomeCash: number;
    originCash: number;
    totalAsset: number;
    totalCost: number;
    cashFlowList: CashFlowRecord[];
    xirrAnnualized: number;
    hkdCnyRate?: number;
  };

  type CashFlowRecord = {
    date: string;
    amount: number;
  };

  type Stock = {
    code: string;
    name: string;
    priceNow: number;
    offsetToday: number;
    offsetTodayRatio: number;
    holdCount: number;
    holdCost: number;
    overallCost: number;
    totalValue: number;
    totalValueYesterday: number;
    offsetCurrent: number;
    offsetCurrentRatio: number;
    offsetTotal: number;
    moneyWeightedReturn: number;
    totalOffsetToday: number;
    isNew: boolean;
    stockType: string;
    holdingDuration: number;
    swIndustry?: { code: string; name: string } | null;
  };

  type Operation = {
    date: string;
    type: string;
    price: number;
    count: number;
    fee: number;
    /** 港股通人民币成交金额；非港股可为空 */
    amount?: number | null;
    comment: string;
    cash: number;
    stock: number;
    reserve: number;
  };

  type DividendResult = ApiResult<DividendUpdate[]>;

  type DividendUpdate = {
    code: string;
    name: string;
  };

  type ClearCacheResult = ApiResult<{ deletedCount: number }>;

  type WatchItem = {
    code: string;
    name: string;
    priceNow: number | null;
    offsetToday: number;
    offsetTodayRatio: number;
    histHigh: number | null;
    pb: number | null;
    pe: number | null;
    risk: string;
    opportunity: string;
    leftPoint: number | null;
    trendPoint: number | null;
    bloodPoint: number | null;
    hidden: boolean;
  };

  type WatchlistResult = ApiResult<WatchItem[]>;

  type TradingTimeStatus = {
    market: 'cn' | 'hk';
    isTrading: boolean;
    message: string;
  };

  type TradingStatusResult = ApiResult<TradingTimeStatus[]>;

  type NavBenchmarkKey = 'hs300' | 'cyb' | 'kc50';

  type NavBenchmarkCloses = {
    hs300: number | null;
    cyb: number | null;
    kc50: number | null;
  };

  type NavBenchmarkMeta = {
    key: NavBenchmarkKey;
    code: string;
    name: string;
    availableFrom: string;
  };

  type NavPoint = {
    date: string;
    nav: number;
    navDisplay: number;
    benchmarks?: NavBenchmarkCloses;
  };

  type NavMaxNavMarker = {
    date: string;
    display: number;
  };

  type NavDrawdownPeriod = {
    peakDate: string;
    troughDate: string;
    endDate: string;
    recovered: boolean;
    recoverDays: number | null;
  };

  type NavMetrics = {
    totalReturn: number;
    annualizedReturn: number;
    sharpeRatio: number;
    maxDrawdown: number;
    calmarRatio: number;
    winRate: number;
    winDays: number;
    tradingDays: number;
    maxNav: NavMaxNavMarker | null;
    drawdown: NavDrawdownPeriod | null;
  };

  type NavYearPnl = {
    year: number;
    profit: number;
    returnRatio: number;
    partial: boolean;
    startNav: number;
    endNav: number;
    metrics: NavMetrics;
  };

  type NavAnalysisData = {
    points: NavPoint[];
    metrics: NavMetrics;
    benchmarks?: NavBenchmarkMeta[];
    yearly?: NavYearPnl[];
    incomeCash: number;
    originCash: number;
    lastDate: string | null;
    updatedAt: string | null;
  };

  type NavAnalysisResult = ApiResult<NavAnalysisData>;

  type NavRefreshResult = ApiResult<{
    written: number;
    pointCount: number;
    analysis: NavAnalysisData;
  }>;
}
