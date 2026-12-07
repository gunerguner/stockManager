import { Button, Space, Typography } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useIsMobile } from '@/hooks/useIsMobile';
import './index.less';

type NavToolbarProps = {
  lastDate?: string | null;
  refreshing?: boolean;
  onIncrementalRefresh: () => void;
  onRangeRefresh: () => void;
  onFullRefresh: () => void;
};

export const NavToolbar: React.FC<NavToolbarProps> = ({
  lastDate,
  refreshing = false,
  onIncrementalRefresh,
  onRangeRefresh,
  onFullRefresh,
}) => {
  const isMobile = useIsMobile();

  return (
    <Space
      className="nav-toolbar"
      wrap
      size="middle"
      styles={{ root: { width: '100%' } }}
    >
      {lastDate ? (
        <Typography.Text type="secondary" className="nav-toolbar__meta">
          最近收盘日：{lastDate}
        </Typography.Text>
      ) : null}
      <Space className="nav-toolbar__actions" wrap>
        <Button
          type="primary"
          ghost
          icon={<ReloadOutlined />}
          loading={refreshing}
          onClick={onIncrementalRefresh}
          size={isMobile ? 'small' : 'middle'}
        >
          增量刷新
        </Button>
        <Button
          loading={refreshing}
          onClick={onRangeRefresh}
          size={isMobile ? 'small' : 'middle'}
        >
          区间刷新
        </Button>
        <Button
          danger
          ghost
          loading={refreshing}
          onClick={onFullRefresh}
          size={isMobile ? 'small' : 'middle'}
        >
          全量刷新
        </Button>
      </Space>
    </Space>
  );
};
