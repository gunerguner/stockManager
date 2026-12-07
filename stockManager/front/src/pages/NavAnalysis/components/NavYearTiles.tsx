import { Tooltip } from 'antd';
import { formatAmount, formatDecimalRatio } from '@/utils/format/stock';
import { useProfitLossColors } from '@/hooks/useProfitLossColors';

type NavYearTilesProps = {
  years: API.NavYearPnl[];
  selectedYear?: number | null;
  onYearHover?: (year: number | null) => void;
  onYearSelect?: (year: number) => void;
};

function formatSignedAmount(value: number): string {
  const text = formatAmount(value, { grouped: true });
  return value > 0 ? `+${text}` : text;
}

function formatSignedRatio(value: number): string {
  const text = formatDecimalRatio(value);
  return value > 0 ? `+${text}` : text;
}

function formatNav(value: number | undefined): string {
  return value != null && Number.isFinite(value) ? value.toFixed(4) : '—';
}

function tileTone(year: API.NavYearPnl): 'up' | 'down' | 'flat' {
  const signal = year.returnRatio !== 0 ? year.returnRatio : year.profit;
  if (signal > 0) return 'up';
  if (signal < 0) return 'down';
  return 'flat';
}

export const NavYearTiles: React.FC<NavYearTilesProps> = ({
  years,
  selectedYear = null,
  onYearHover,
  onYearSelect,
}) => {
  const { colorFromValue } = useProfitLossColors();

  return (
    <div
      className="nav-year-tiles"
      role="group"
      aria-label="年度盈亏"
      onMouseLeave={() => onYearHover?.(null)}
    >
      {years.map((year) => {
        const tone = tileTone(year);
        const selected = year.year === selectedYear;
        return (
          <Tooltip
            key={year.year}
            title={
              <span>
                初始净值 {formatNav(year.startNav)}
                <br />
                最终净值 {formatNav(year.endNav)}
              </span>
            }
          >
            <button
              type="button"
              className={`nav-year-tile nav-year-tile--${tone}${selected ? ' nav-year-tile--selected' : ''}`}
              aria-pressed={selected}
              onClick={() => onYearSelect?.(year.year)}
              onMouseEnter={() => onYearHover?.(year.year)}
            >
              <div className="nav-year-tile__year">
                {year.year}
                {year.partial ? <span className="nav-year-tile__partial">至今</span> : null}
              </div>
              <div
                className="nav-year-tile__profit"
                style={{ color: colorFromValue(year.profit) }}
              >
                {formatSignedAmount(year.profit)}
              </div>
              <div
                className="nav-year-tile__ratio"
                style={{ color: colorFromValue(year.returnRatio) }}
              >
                {formatSignedRatio(year.returnRatio)}
              </div>
            </button>
          </Tooltip>
        );
      })}
    </div>
  );
};
