import { useCallback, useMemo, useState } from 'react';
import { Empty, Spin, theme, Typography } from 'antd';
import { useIsMobile } from '@/hooks/useIsMobile';
import { useProfitLossColors } from '@/hooks/useProfitLossColors';
import { NavChart } from './NavChart';
import { NavMetricsPanel } from './NavMetrics';
import { NavYearTiles } from './NavYearTiles';
import {
  BENCHMARK_LINE_COLOR,
  emptyNavMetrics,
  excessByBenchmark,
  filterNavPoints,
  navHasBenchmarkClose,
  navKeepDates,
  yearBoundaryDates,
} from './navStat';
import './index.less';

const EMPTY_BENCHMARKS: API.NavBenchmarkMeta[] = [];
const EMPTY_YEARS: API.NavYearPnl[] = [];

function formatSignedPct(value: number): string {
  return `${value > 0 ? '+' : ''}${(value * 100).toFixed(2)}%`;
}

type NavContentProps = {
  data: API.NavAnalysisData | null;
  loading?: boolean;
  refreshing?: boolean;
};

export const NavContent: React.FC<NavContentProps> = ({
  data,
  loading = false,
  refreshing = false,
}) => {
  const isMobile = useIsMobile();
  const { token } = theme.useToken();
  const { colorFromValue } = useProfitLossColors();
  const [showDrawdown, setShowDrawdown] = useState(false);
  const [hoveredYear, setHoveredYear] = useState<number | null>(null);
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [hiddenKeys, setHiddenKeys] = useState<API.NavBenchmarkKey[]>([]);
  const toggleBenchmark = useCallback((key: API.NavBenchmarkKey) => {
    setHiddenKeys((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
    );
  }, []);

  const yearly = data?.yearly ?? EMPTY_YEARS;
  const selected = yearly.find((item) => item.year === selectedYear);
  const activeYear = selected?.year ?? null;
  const metrics = selected?.metrics ?? data?.metrics ?? emptyNavMetrics();
  const yearBounds = useMemo(
    () =>
      yearly.flatMap((item) => {
        const boundary = yearBoundaryDates(data?.points ?? [], item.year);
        return boundary ? [{ year: item.year, ...boundary }] : [];
      }),
    [data?.points, yearly],
  );
  const yearSpan = useMemo(
    () =>
      activeYear == null && hoveredYear != null
        ? (yearBounds.find((item) => item.year === hoveredYear) ?? null)
        : null,
    [activeYear, hoveredYear, yearBounds],
  );
  const keepDates = useMemo(() => {
    if (activeYear != null) return [];
    return [
      ...navKeepDates(metrics),
      ...yearBounds.flatMap((item) => [item.start, item.end]),
    ];
  }, [activeYear, metrics, yearBounds]);

  const filteredPoints = useMemo(
    () => filterNavPoints(data?.points ?? [], activeYear, keepDates),
    [activeYear, data?.points, keepDates],
  );
  const latestNav = filteredPoints.at(-1)?.navDisplay ?? null;
  const benchmarks = data?.benchmarks ?? EMPTY_BENCHMARKS;
  const excessByKey = useMemo(
    () => excessByBenchmark(data?.points ?? [], activeYear),
    [activeYear, data?.points],
  );
  const benchmarkSynced = navHasBenchmarkClose(data?.points ?? []);

  return (
    <Spin spinning={loading || refreshing}>
      {!loading && filteredPoints.length === 0 ? (
        <Empty
          description="暂无净值数据，请先点击「全量刷新」生成"
          styles={{ root: { padding: '48px 0' } }}
        />
      ) : (
        <>
          <NavMetricsPanel
            metrics={metrics}
            latestNav={latestNav}
            showDrawdown={showDrawdown}
            onToggleDrawdown={() => setShowDrawdown((v) => !v)}
          />
          <div className="nav-chart">
            {benchmarks.length > 0 ? (
              <div className="nav-legend" role="group" aria-label="指数显影与区间超额">
                <span className="nav-legend__item nav-legend__item--static">
                  <i
                    className="nav-legend__swatch"
                    style={{ background: token.colorPrimary }}
                  />
                  <span className="nav-legend__name">净值</span>
                </span>
                {benchmarks.map((meta) => {
                  const excess = excessByKey[meta.key] ?? null;
                  const hidden = hiddenKeys.includes(meta.key);
                  const text = excess == null ? '—' : formatSignedPct(excess);
                  return (
                    <button
                      key={meta.key}
                      type="button"
                      className={`nav-legend__item${hidden ? ' nav-legend__item--off' : ''}`}
                      aria-pressed={!hidden}
                      onClick={() => toggleBenchmark(meta.key)}
                    >
                      <i
                        className="nav-legend__swatch"
                        style={{ background: BENCHMARK_LINE_COLOR[meta.key] }}
                      />
                      <span className="nav-legend__name">{meta.name}</span>
                      <span className="nav-legend__excess">
                        <span className="nav-legend__excess-label">超额</span>
                        <strong
                          style={{ color: excess == null ? undefined : colorFromValue(excess) }}
                        >
                          {text}
                        </strong>
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : null}
            <NavChart
              points={filteredPoints}
              benchmarks={benchmarks}
              hiddenKeys={hiddenKeys}
              height={isMobile ? 280 : 380}
              maxNav={metrics.maxNav}
              drawdown={metrics.drawdown}
              showDrawdown={showDrawdown}
              yearSpan={yearSpan}
            />
            {yearly.length > 0 ? (
              <NavYearTiles
                years={yearly}
                selectedYear={activeYear}
                onYearHover={setHoveredYear}
                onYearSelect={(year) =>
                  setSelectedYear((current) => (current === year ? null : year))
                }
              />
            ) : null}
            {benchmarks.length > 0 ? (
              <Typography.Text type="secondary" className="nav-chart__note">
                指数为价格指数，不含分红；组合净值含分红。虚线表示该指数在区间起点尚无行情，从自身起点归一，不计算超额。
                {benchmarkSynced ? '' : ' 指数尚未同步，请点「增量刷新」。'}
              </Typography.Text>
            ) : null}
          </div>
        </>
      )}
    </Spin>
  );
};
