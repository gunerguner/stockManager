import type { AxiosResponse } from 'axios';
import type { RequestConfig, RequestOptions } from '@umijs/max';
import { history } from '@umijs/max';
import { getCsrfToken } from '@/utils/browser';
import { isUnauthorized } from '@/utils/api';
import { RESPONSE_STATUS, HTTP_CODE_MESSAGE } from '@/utils/constants';
import { notifyError } from './feedback';
import { LOGIN_PATH } from './constants';

const redirectToLogin = () => {
  if (history.location.pathname !== LOGIN_PATH) {
    history.push(LOGIN_PATH);
  }
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null;

const errorHandler = (error: unknown) => {
  const response = isRecord(error) ? error.response : undefined;
  if (!isRecord(response)) {
    notifyError('网络异常', '您的网络发生异常，无法连接服务器');
    return;
  }

  const { status, statusText, url } = response;
  if (typeof status !== 'number') {
    notifyError('网络异常', '您的网络发生异常，无法连接服务器');
    return;
  }

  const errorText = HTTP_CODE_MESSAGE[status] || (typeof statusText === 'string' ? statusText : '');
  notifyError(`请求错误 ${status}: ${typeof url === 'string' ? url : ''}`, errorText);
};

const requestInterceptor = (url: string, options: RequestOptions) => {
  const method = options.method?.toUpperCase() || 'GET';
  if (['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    return { url, options };
  }

  const csrfToken = getCsrfToken();
  if (!csrfToken) return { url, options };

  return {
    url,
    options: {
      ...options,
      headers: {
        ...options.headers,
        'X-CSRFToken': csrfToken,
      },
    },
  };
};

const readBody = (response: unknown): Record<string, unknown> | undefined => {
  if (!isRecord(response)) return undefined;
  return isRecord(response.data) ? response.data : response;
};

const responseInterceptor = (response: AxiosResponse) => {
  const data = readBody(response);
  if (!data) return response;

  if (typeof data.status === 'number' && isUnauthorized({ status: data.status })) {
    redirectToLogin();
    return response;
  }

  if (data.message && data.status === RESPONSE_STATUS.ERROR && typeof data.message === 'string') {
    notifyError('操作失败', data.message);
  }

  return response;
};

export const request: RequestConfig = {
  timeout: 10000,
  errorConfig: {
    errorHandler,
  },
  requestInterceptors: [requestInterceptor],
  responseInterceptors: [responseInterceptor],
};
