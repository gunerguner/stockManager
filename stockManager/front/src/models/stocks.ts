import { useState, useCallback, useRef } from 'react';
import { getStocks, getOperations } from '@/services/api';
import { hasApiData, isUnauthorized } from '@/utils/api';
import { notifyError } from '@/runtime/feedback';

const DEFAULT_STOCK_DATA: API.StockData = {
  stocks: [],
  overall: {
    offsetCurrent: 0,
    offsetTotal: 0,
    totalValue: 0,
    offsetToday: 0,
    totalCash: 0,
    incomeCash: 0,
    originCash: 0,
    totalAsset: 0,
    totalCost: 0,
    cashFlowList: [],
    xirrAnnualized: 0,
  },
};

export default () => {
  const [stock, setStock] = useState<API.StockData>(DEFAULT_STOCK_DATA);
  const [operations, setOperations] = useState<Record<string, API.Operation[]>>({});
  const [initialized, setInitialized] = useState(false);
  const [loading, setLoading] = useState(false);
  const inflightRef = useRef<Promise<boolean> | null>(null);

  const fetchStockData = useCallback(async () => {
    // in-flight 去重：连点刷新或并发挂载复用同一请求，避免叠加全量回源
    if (inflightRef.current) return inflightRef.current;

    const task = (async () => {
      setLoading(true);
      try {
        const [stocksResponse, operationsResponse] = await Promise.all([
          getStocks(),
          getOperations(),
        ]);

        if (hasApiData(stocksResponse)) {
          setStock(stocksResponse.data);
        }

        if (hasApiData(operationsResponse)) {
          setOperations(operationsResponse.data);
        }

        if (isUnauthorized(stocksResponse)) {
          return false;
        }

        setInitialized(true);
        return true;
      } catch {
        notifyError('加载失败', '获取持仓数据失败，请稍后重试');
        return false;
      } finally {
        setLoading(false);
      }
    })();

    inflightRef.current = task;
    try {
      return await task;
    } finally {
      inflightRef.current = null;
    }
  }, []);

  const setStockData = useCallback((data: API.StockData) => {
    setStock(data);
    setInitialized(true);
  }, []);

  const resetStockData = useCallback(() => {
    setStock(DEFAULT_STOCK_DATA);
    setOperations({});
    setInitialized(false);
    setLoading(false);
  }, []);

  return { stock, operations, initialized, loading, setStockData, fetchStockData, resetStockData };
};
