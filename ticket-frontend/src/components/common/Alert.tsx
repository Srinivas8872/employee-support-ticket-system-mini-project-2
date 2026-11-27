import type { FC, ReactNode } from 'react';
import { Button } from './Button.tsx';

interface AlertProps {
  type?: 'error' | 'warning' | 'info';
  title?: string;
  message: string;
  onRetry?: () => void;
  actionText?: string;
  children?: ReactNode;
}

export const Alert: FC<AlertProps> = ({
  type = 'error',
  title,
  message,
  onRetry,
  actionText = 'Retry',
  children,
}) => {
  const colors = {
    error: {
      bg: '#fef2f2',
      border: '#fecaca',
      title: '#991b1b',
      text: '#7f1d1d',
    },
    warning: {
      bg: '#fffbeb',
      border: '#fde68a',
      title: '#92400e',
      text: '#78350f',
    },
    info: {
      bg: '#eff6ff',
      border: '#bfdbfe',
      title: '#1e40af',
      text: '#1e3a8a',
    },
  }[type];

  return (
    <div
      role="alert"
      style={{
        backgroundColor: colors.bg,
        border: `1px solid ${colors.border}`,
        borderRadius: '8px',
        padding: '16px 20px',
        margin: '16px 0',
        textAlign: 'left',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '16px' }}>
        <div>
          {title && (
            <h4
              style={{
                margin: '0 0 6px 0',
                fontSize: '0.9375rem',
                fontWeight: 600,
                color: colors.title,
              }}
            >
              {title}
            </h4>
          )}
          <p
            style={{
              margin: 0,
              fontSize: '0.875rem',
              color: colors.text,
              lineHeight: 1.5,
            }}
          >
            {message}
          </p>
          {children}
        </div>
        {onRetry && (
          <Button
            type="button"
            variant="outline"
            onClick={onRetry}
            style={{
              flexShrink: 0,
              borderColor: colors.title,
              color: colors.title,
              padding: '6px 14px',
              fontSize: '0.8125rem',
            }}
          >
            {actionText}
          </Button>
        )}
      </div>
    </div>
  );
};
