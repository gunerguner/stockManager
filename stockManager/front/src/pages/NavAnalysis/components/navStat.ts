/** 「全部」区间图表采样步长（交易日点数，非整日历天） */
const ALL_RANGE_CHART_STEP = 5;

function insertKeepDates(
  points: API.NavPoint[],
  sampled: API.NavPoint[],
  keepDates: string[],
): API.NavPoint[] {
  if (!keepDates.length) return sampled;
  const byDate = new Map(points.map((p) => [p.date, p]));
  const present = new Set(sampled.map((p) => p.date));
  const extras = keepDates.flatMap((date) => {
    const point = byDate.get(date);
    if (!point || present.has(date)) return [];
    present.add(date);
    return [point];
  });
  return extras.length
    ? [...sampled, ...extras].toSorted((a, b) => a.date.localeCompare(b.date))
    : sampled;
}

/** 按步长降采样；始终保留首尾，并插入 keepDates（最高/回撤锚点）。 */
export function downsampleNavPoints(
  points: API.NavPoint[],
  step: number,
  keepDates: string[] = [],
): API.NavPoint[] {
  if (points.length <= 2 || step <= 1) {
    return insertKeepDates(points, [...points], keepDates);
  }
  const sampled = points.filter((_, i) => i % step === 0);
  const last = points.at(-1);
  if (last && sampled.at(-1)?.date !== last.date) {
    sampled.push(last);
  }
  return insertKeepDates(points, sampled, keepDates);
}

/** 该自然年在序列上的下标。起点为上一年最后收盘，首年用序列第一天。 */
function yearSpanIndices(
  points: API.NavPoint[],
  year: number,
): { start: number; end: number } | null {
  const first = points.findIndex((point) => Number(point.date.slice(0, 4)) === year);
  if (first < 0) return null;
  let last = first;
  while (
    last + 1 < points.length &&
    Number(points[last + 1].date.slice(0, 4)) === year
  ) {
    last += 1;
  }
  return { start: first > 0 ? first - 1 : first, end: last };
}

/** 按自然年切日期，不降采样。year 为空时返回全量。 */
export function sliceNavPointsByYear(
  points: API.NavPoint[],
  year: number | null,
): API.NavPoint[] {
  if (!points.length || year == null) return points;
  const span = yearSpanIndices(points, year);
  if (!span) return [];
  return points.slice(span.start, span.end + 1);
}

/** 相对某指数的累计超额：(组合区间涨跌+1) / (指数区间涨跌+1) - 1。锚点当天没有指数收盘时返回 null。 */
export function excessReturnVs(
  points: API.NavPoint[],
  year: number | null,
  key: API.NavBenchmarkKey,
): number | null {
  const sliced = sliceNavPointsByYear(points, year);
  if (sliced.length < 2) return null;
  const start = sliced[0];
  const end = sliced.at(-1);
  if (!start || !end) return null;
  const navStart = start.navDisplay;
  const navEnd = end.navDisplay;
  const idxStart = start.benchmarks?.[key];
  const idxEnd = end.benchmarks?.[key];
  if (
    !positiveClose(navStart) ||
    !positiveClose(navEnd) ||
    !positiveClose(idxStart) ||
    !positiveClose(idxEnd)
  ) {
    return null;
  }
  return navEnd / navStart / (idxEnd / idxStart) - 1;
}

/** 全部区间降采样；选中自然年时按年界截取、不降采样。指标由后端按同一窗口算好。 */
export function filterNavPoints(
  points: API.NavPoint[],
  year: number | null,
  keepDates: string[] = [],
): API.NavPoint[] {
  const sliced = sliceNavPointsByYear(points, year);
  if (!sliced.length || year != null) return sliced;
  return downsampleNavPoints(sliced, ALL_RANGE_CHART_STEP, keepDates);
}

export function emptyNavMetrics(): API.NavMetrics {
  return {
    totalReturn: 0,
    annualizedReturn: 0,
    sharpeRatio: 0,
    maxDrawdown: 0,
    calmarRatio: 0,
    winRate: 0,
    winDays: 0,
    tradingDays: 0,
    maxNav: null,
    drawdown: null,
  };
}

const BENCHMARK_KEYS = ['hs300', 'cyb', 'kc50'] as const;

export const BENCHMARK_LINE_COLOR: Record<API.NavBenchmarkKey, string> = {
  hs300: '#8B5CF6',
  cyb: '#F6BD16',
  kc50: '#5AD8A6',
};

function isBenchmarkKey(key: string): key is API.NavBenchmarkKey {
  return (BENCHMARK_KEYS as readonly string[]).includes(key);
}

export function excessByBenchmark(
  points: API.NavPoint[],
  year: number | null,
): Record<API.NavBenchmarkKey, number | null> {
  return Object.fromEntries(
    BENCHMARK_KEYS.map((key) => [key, excessReturnVs(points, year, key)]),
  ) as Record<API.NavBenchmarkKey, number | null>;
}

function positiveClose(value: number | null | undefined): value is number {
  return value != null && value > 0;
}

export type RebasedBenchmarkLine = {
  key: API.NavBenchmarkKey;
  name: string;
  sharedAnchor: boolean;
  startDate: string | null;
  values: (number | null)[];
};

/** 组合与指数都相对当前序列第一个点归一。指数在锚点无收盘时改用自身首个有效点。 */
export function rebaseNavPoints(
  points: API.NavPoint[],
  metas: API.NavBenchmarkMeta[],
): { portfolio: number[]; lines: RebasedBenchmarkLine[] } {
  const displays = points.map((point) => point.navDisplay);
  const base = displays[0];
  const portfolio =
    base != null && base > 0 ? displays.map((value) => value / base) : displays;

  const lines = metas.flatMap((meta): RebasedBenchmarkLine[] => {
    if (!isBenchmarkKey(meta.key)) return [];
    const closes = points.map((point) => point.benchmarks?.[meta.key] ?? null);
    const anchorClose = closes[0];
    if (positiveClose(anchorClose)) {
      return [
        {
          key: meta.key,
          name: meta.name,
          sharedAnchor: true,
          startDate: points[0]?.date ?? null,
          values: closes.map((close) =>
            positiveClose(close) ? close / anchorClose : null,
          ),
        },
      ];
    }
    const firstIdx = closes.findIndex((close) => positiveClose(close));
    if (firstIdx < 0) {
      return [
        {
          key: meta.key,
          name: meta.name,
          sharedAnchor: false,
          startDate: null,
          values: closes.map(() => null),
        },
      ];
    }
    const ownBase = closes[firstIdx] as number;
    return [
      {
        key: meta.key,
        name: meta.name,
        sharedAnchor: false,
        startDate: points[firstIdx]?.date ?? null,
        values: closes.map((close, index) =>
          index >= firstIdx && positiveClose(close) ? close / ownBase : null,
        ),
      },
    ];
  });

  return { portfolio, lines };
}

export function navHasBenchmarkClose(points: API.NavPoint[]): boolean {
  return points.some((point) =>
    BENCHMARK_KEYS.some((key) => point.benchmarks?.[key] != null),
  );
}

export type YearBoundary = {
  start: string;
  end: string;
};

/** 该自然年在全量净值序列上的起止交易日。起点为上一年最后收盘，首年用序列第一天。 */
export function yearBoundaryDates(
  points: API.NavPoint[],
  year: number,
): YearBoundary | null {
  const span = yearSpanIndices(points, year);
  if (!span) return null;
  return { start: points[span.start].date, end: points[span.end].date };
}

export function navKeepDates(metrics: API.NavMetrics): string[] {
  const { maxNav, drawdown } = metrics;
  return [
    maxNav?.date,
    drawdown?.peakDate,
    drawdown?.troughDate,
    drawdown?.endDate,
  ].filter((d): d is string => Boolean(d));
}
