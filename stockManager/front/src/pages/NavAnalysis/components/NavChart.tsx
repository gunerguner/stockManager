import React, { useEffect, useRef } from 'react';
import * as echarts from 'echarts/core';
import { LineChart } from 'echarts/charts';
import {
  GridComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { theme } from 'antd';
import { useModel } from '@umijs/max';
import {
  BENCHMARK_LINE_COLOR,
  rebaseNavPoints,
  type RebasedBenchmarkLine,
} from './navStat';

echarts.use([
  LineChart,
  GridComponent,
  MarkLineComponent,
  TooltipComponent,
  CanvasRenderer,
]);

type NavChartProps = {
  points: API.NavPoint[];
  benchmarks?: API.NavBenchmarkMeta[];
  hiddenKeys?: API.NavBenchmarkKey[];
  height?: number;
  maxNav?: API.NavMaxNavMarker | null;
  drawdown?: API.NavDrawdownPeriod | null;
  showDrawdown?: boolean;
  yearSpan?: { year: number; start: string; end: string } | null;
};

const PORTFOLIO_NAME = '净值';

function formatSignedPct(value: number): string {
  const pct = (value - 1) * 100;
  const sign = pct > 0 ? '+' : '';
  return `${sign}${pct.toFixed(2)}%`;
}

function formatLevel(value: number | null | undefined): string {
  return value != null && Number.isFinite(value) ? value.toFixed(4) : '—';
}

function tooltipHtml(options: {
  date: string;
  compare: boolean;
  portfolio: number | null;
  lines: RebasedBenchmarkLine[];
  index: number;
}): string {
  const { date, compare, portfolio, lines, index } = options;
  const rows = [date, `净值　${formatLevel(portfolio)}${compare && portfolio != null ? `　${formatSignedPct(portfolio)}` : ''}`];
  for (const line of lines) {
    const value = line.values[index];
    if (value == null) {
      rows.push(
        `${line.name}　—${line.sharedAnchor ? '' : '　尚未覆盖'}`,
      );
      continue;
    }
    let extra = '';
    if (compare && line.sharedAnchor && portfolio != null && portfolio !== 0 && value !== 0) {
      const excess = portfolio / value - 1;
      const sign = excess > 0 ? '+' : '';
      extra = `　超额 ${sign}${(excess * 100).toFixed(2)}%`;
    } else if (compare && !line.sharedAnchor && line.startDate) {
      extra = `　自 ${line.startDate} 起`;
    }
    rows.push(`${line.name}　${formatLevel(value)}　${formatSignedPct(value)}${extra}`);
  }
  return rows.join('<br/>');
}

export const NavChart: React.FC<NavChartProps> = ({
  points,
  benchmarks = [],
  hiddenKeys = [],
  height = 360,
  maxNav = null,
  drawdown = null,
  showDrawdown = false,
  yearSpan = null,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<echarts.ECharts | null>(null);
  const { token } = theme.useToken();
  const { actualTheme } = useModel('theme');

  useEffect(() => {
    if (!containerRef.current) return;
    const chart = echarts.init(containerRef.current);
    chartRef.current = chart;
    const onResize = () => chart.resize();
    window.addEventListener('resize', onResize);
    return () => {
      window.removeEventListener('resize', onResize);
      chart.dispose();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    const chart = chartRef.current;
    if (!chart) return;

    const dates = points.map((p) => p.date);
    const dateSet = new Set(dates);
    const rebased = rebaseNavPoints(points, benchmarks);
    const hidden = new Set(hiddenKeys);
    const visibleLines = rebased.lines.filter((line) => !hidden.has(line.key));
    const compare = visibleLines.length > 0;
    const portfolioValues = compare
      ? rebased.portfolio
      : points.map((p) => p.navDisplay);

    type MarkLineItem = {
      xAxis: string;
      label?: {
        show?: boolean;
        position?: 'end';
        distance?: number;
        rotate?: number;
        color?: string;
        formatter?: string;
      };
      lineStyle?: {
        type?: 'dashed' | 'solid';
        width?: number;
        color?: string;
      };
    };

    const dashedMark = (
      xAxis: string,
      formatter: string,
      color: string,
    ): MarkLineItem => ({
      xAxis,
      label: {
        show: formatter.length > 0,
        position: 'end',
        distance: 6,
        rotate: 0,
        color: token.colorTextSecondary,
        formatter,
      },
      lineStyle: { type: 'dashed', width: 1, color },
    });
    const drawdownMarks =
      showDrawdown && drawdown
        ? [
            { date: drawdown.peakDate, formatter: '回撤起点', color: token.colorError },
            { date: drawdown.troughDate, formatter: '最大回撤', color: token.colorError },
            {
              date: drawdown.endDate,
              formatter: drawdown.recovered
                ? `收复 · ${drawdown.recoverDays ?? 0}天`
                : '尚未收复',
              color: drawdown.recovered
                ? token.colorError
                : token.colorErrorBorder || token.colorError,
            },
          ].flatMap((mark) =>
            dateSet.has(mark.date) ? [dashedMark(mark.date, mark.formatter, mark.color)] : [],
          )
        : [];
    const yearMarks: MarkLineItem[] = [];
    if (yearSpan) {
      const { year, start, end } = yearSpan;
      const spanDates = [...new Set([start, end])].filter((date) => dateSet.has(date));
      spanDates.forEach((date, index) => {
        yearMarks.push(dashedMark(date, index === 0 ? String(year) : '', token.colorText));
      });
    }
    const markData: MarkLineItem[] = [
      ...(maxNav && dateSet.has(maxNav.date) && portfolioValues.length > 1
        ? [
            dashedMark(
              maxNav.date,
              `最高 ${Number(maxNav.display).toFixed(4)}`,
              token.colorWarning,
            ),
          ]
        : []),
      ...drawdownMarks,
      ...yearMarks,
    ];

    const markLine =
      markData.length > 0
        ? {
            symbol: 'none' as const,
            silent: true,
            animation: false,
            data: markData,
          }
        : undefined;

    chart.setOption(
      {
        animation: false,
        backgroundColor: 'transparent',
        grid: { left: 48, right: 16, top: 36, bottom: 32 },
        tooltip: {
          trigger: 'axis',
          formatter: (raw: unknown) => {
            const items = Array.isArray(raw) ? raw : [raw];
            const index = (items[0] as { dataIndex?: number } | undefined)?.dataIndex ?? 0;
            return tooltipHtml({
              date: dates[index] ?? '',
              compare,
              portfolio: portfolioValues[index] ?? null,
              lines: visibleLines,
              index,
            });
          },
        },
        xAxis: {
          type: 'category',
          data: dates,
          boundaryGap: false,
          axisLine: { lineStyle: { color: token.colorBorderSecondary } },
          axisLabel: { color: token.colorTextSecondary },
        },
        yAxis: {
          type: 'value',
          scale: true,
          splitLine: { lineStyle: { color: token.colorBorderSecondary, type: 'dashed' } },
          axisLabel: {
            color: token.colorTextSecondary,
            formatter: (v: number) => v.toFixed(2),
          },
        },
        series: [
          {
            name: PORTFOLIO_NAME,
            type: 'line',
            data: portfolioValues.map((value) =>
              value != null ? Number(value.toFixed(6)) : null,
            ),
            showSymbol: false,
            smooth: 0.15,
            color: token.colorPrimary,
            itemStyle: { color: token.colorPrimary, borderWidth: 0 },
            lineStyle: { width: 2, color: token.colorPrimary },
            areaStyle: {
              color: token.colorPrimaryBg,
              opacity: 0.45,
            },
            markLine,
          },
          ...visibleLines.map((line) => ({
            name: line.name,
            type: 'line' as const,
            data: line.values.map((value) =>
              value != null ? Number(value.toFixed(6)) : null,
            ),
            showSymbol: false,
            symbol: 'circle',
            smooth: false,
            connectNulls: false,
            color: BENCHMARK_LINE_COLOR[line.key],
            itemStyle: {
              color: BENCHMARK_LINE_COLOR[line.key],
              borderColor: BENCHMARK_LINE_COLOR[line.key],
              borderWidth: 0,
            },
            lineStyle: {
              width: 1.5,
              type: line.sharedAnchor ? ('solid' as const) : ('dashed' as const),
              color: BENCHMARK_LINE_COLOR[line.key],
            },
          })),
        ],
      },
      true,
    );
    chart.resize();
  }, [
    points,
    benchmarks,
    hiddenKeys,
    token,
    actualTheme,
    maxNav,
    drawdown,
    showDrawdown,
    yearSpan,
  ]);

  return <div ref={containerRef} style={{ width: '100%', height }} />;
};
