import { notification as staticNotification } from 'antd';

type NoticeContent = {
  title: string;
  description?: string;
};

type NoticeApi = {
  error: (content: NoticeContent) => void;
  success: (content: NoticeContent) => void;
};

let appNotice: NoticeApi | null = null;

/** 由挂在 antd App 下的组件注入，让 model / 拦截器也能用到主题上下文。 */
export const bindAppNotice = (api: NoticeApi) => {
  appNotice = api;
};

const emit = (kind: keyof NoticeApi, content: NoticeContent) => {
  // getInitialState 发生在 App 挂载之前，此时还没有 useApp 实例。
  const api = appNotice ?? staticNotification;
  api[kind](content);
};

export const notifyError = (title: string, description?: string) => {
  emit('error', { title, description });
};

export const notifySuccess = (title: string, description?: string) => {
  emit('success', { title, description });
};
