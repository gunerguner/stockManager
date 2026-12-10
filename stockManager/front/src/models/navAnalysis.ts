import { useCallback, useState } from 'react';
import {
  getNavAnalysis,
  refreshNav,
  type NavRefreshMode,
  type NavRefreshSpan,
} from '@/services/api';
import { hasApiData, isApiSuccess, isUnauthorized } from '@/utils/api';
import { notifyError, notifySuccess } from '@/runtime/feedback';

export default () => {
  const [data, setData] = useState<API.NavAnalysisData | null>(null);
  const [initialized, setInitialized] = useState(false);
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const fetchNavAnalysis = useCallback(async () => {
    setLoading(true);
    try {
      const res = await getNavAnalysis({
        timeout: 30000,
        skipErrorHandler: true,
      });
      if (hasApiData(res) && res.data) {
        setData(res.data);
      } else {
        setData(null);
      }
      if (isUnauthorized(res)) {
        return false;
      }
      setInitialized(true);
      return true;
    } catch {
      notifyError('加载失败', '获取净值分析失败，请稍后重试');
      setData(null);
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshNavData = useCallback(
    async (mode: NavRefreshMode, span?: NavRefreshSpan) => {
      setRefreshing(true);
      try {
        const res = await refreshNav(
          mode,
          {
            timeout: 300000,
            skipErrorHandler: true,
          },
          span,
        );
        if (isApiSuccess(res)) {
          const spanLabel =
            span === 'week' ? '近一周' : span === 'quarter' ? '近三月' : '近一月';
          notifySuccess(
            '刷新成功',
            mode === 'full'
              ? `全量刷新完成，共 ${res.data?.pointCount ?? 0} 个交易日`
              : mode === 'recent'
                ? `${spanLabel}刷新完成，写入 ${res.data?.written ?? 0} 天`
                : `增量刷新完成，写入 ${res.data?.written ?? 0} 天`,
          );
          if (res.data?.analysis) {
            setData(res.data.analysis);
          } else {
            await fetchNavAnalysis();
          }
          return true;
        }
        notifyError('刷新失败', res.message || '刷新净值失败，请稍后重试');
        return false;
      } catch {
        notifyError('刷新失败', '刷新净值失败，请稍后重试');
        return false;
      } finally {
        setRefreshing(false);
      }
    },
    [fetchNavAnalysis],
  );

  const resetNavAnalysis = useCallback(() => {
    setData(null);
    setInitialized(false);
    setLoading(false);
    setRefreshing(false);
  }, []);

  return {
    data,
    initialized,
    loading,
    refreshing,
    fetchNavAnalysis,
    refreshNavData,
    resetNavAnalysis,
  };
};
