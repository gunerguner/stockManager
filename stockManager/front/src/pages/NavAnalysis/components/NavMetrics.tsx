import React from 'react';
import { Statistic, Tooltip } from 'antd';
import { getHeaderStatisticStyles } from '@/components/Common/statisticStyles';
import { useIsMobile } from '@/hooks/useIsMobile';
import { useProfitLossColors } from '@/hooks/useProfitLossColors';
import './index.less';

type NavMetricsProps = {
  metrics: API.NavMetrics;
  latestNav?: number | null;
  showDrawdown?: boolean;
  onToggleDrawdown?: () => void;
};

export const NavMetricsPanel: React.FC<NavMetricsProps> = ({
  metrics,
  latestNav,
  showDrawdown = false,
  onToggleDrawdown,
}) => {
  const isMobile = useIsMobile();
  const { colorFromValue } = useProfitLossColors();

  const canToggleDrawdown =
    Boolean(onToggleDrawdown) &&
    Boolean(metrics.drawdown) &&
    Math.abs(metrics.maxDrawdown) > 1e-12;

  const items: {
    title: string;
    value: number;
    precision: number;
    suffix?: string;
    color?: string;
    clickable?: boolean;
    hint?: string;
  }[] = [
    ...(latestNav != null
      ? [
          {
            title: '最新净值',
            value: latestNav,
            precision: 4,
            color: colorFromValue(latestNav - 1),
          },
        ]
      : []),
    {
      title: '总收益',
      value: metrics.totalReturn * 100,
      precision: 2,
      suffix: '%',
      color: colorFromValue(metrics.totalReturn),
      hint: '总收益为区间累计涨跌。自然年以上一周期最后交易日收盘为起点，以计入区间首日涨跌。',
    },
    {
      title: '年化收益',
      value: metrics.annualizedReturn * 100,
      precision: 2,
      suffix: '%',
      color: colorFromValue(metrics.annualizedReturn),
      hint: '年化为时间加权（剔出入金），均与资金加权的 XIRR 口径不同。',
    },
    {
      title: '夏普比率',
      value: metrics.sharpeRatio,
      precision: 2,
      color: colorFromValue(metrics.sharpeRatio),
      hint: '夏普无风险利率按 0 计算。',
    },
    {
      title: '最大回撤',
      value: metrics.maxDrawdown * 100,
      precision: 2,
      suffix: '%',
      color: colorFromValue(metrics.maxDrawdown),
      clickable: canToggleDrawdown,
    },
    {
      title: '卡玛比率',
      value: metrics.calmarRatio,
      precision: 2,
      color: colorFromValue(metrics.calmarRatio),
    },
    {
      title: '胜率',
      value: metrics.winRate * 100,
      precision: 2,
      suffix: '%',
      color:
        metrics.tradingDays > 0
          ? colorFromValue(metrics.winRate - 0.5)
          : undefined,
      hint: `盈利交易日 / 交易日：${metrics.winDays} / ${metrics.tradingDays}`,
    },
  ];

  const gridStyle: React.CSSProperties & Record<'--nav-metric-count', number> = {
    '--nav-metric-count': items.length,
  };

  return (
    <div className="nav-metrics">
      <div className="nav-metrics__grid" style={gridStyle}>
        {items.map((item) => {
          const isDrawdown = item.title === '最大回撤';
          const active = isDrawdown && showDrawdown;
          const itemClass = [
            'nav-metrics__item',
            item.hint ? 'nav-metrics__item--hint' : '',
            item.clickable ? 'nav-metrics__item--clickable' : '',
            active ? 'nav-metrics__item--active' : '',
          ]
            .filter(Boolean)
            .join(' ');
          const card = (
            <div
              className={itemClass}
              role={item.clickable ? 'button' : undefined}
              tabIndex={item.clickable ? 0 : undefined}
              title={
                item.clickable
                  ? showDrawdown
                    ? '点击关闭图表上回撤标注'
                    : '点击在图表上标注回撤区间'
                  : undefined
              }
              aria-pressed={item.clickable ? showDrawdown : undefined}
              onClick={item.clickable ? onToggleDrawdown : undefined}
              onKeyDown={
                item.clickable
                  ? (e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        onToggleDrawdown?.();
                      }
                    }
                  : undefined
              }
            >
              <Statistic
                title={
                  item.hint ? (
                    <span className="nav-metrics__label">{item.title}</span>
                  ) : (
                    item.title
                  )
                }
                value={item.value}
                precision={item.precision}
                suffix={item.suffix}
                styles={getHeaderStatisticStyles(isMobile, item.color)}
              />
            </div>
          );
          const cell = item.hint ? (
            <Tooltip
              title={item.hint}
              placement="bottom"
              styles={{ root: { maxWidth: 360 } }}
            >
              {card}
            </Tooltip>
          ) : (
            card
          );
          return (
            <div key={item.title} className="nav-metrics__cell">
              {cell}
            </div>
          );
        })}
      </div>
    </div>
  );
};
