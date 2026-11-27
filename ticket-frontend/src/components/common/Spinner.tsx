import type { FC } from 'react';

interface SpinnerProps {
  label?: string;
  size?: 'small' | 'medium' | 'large';
  className?: string;
}

export const Spinner: FC<SpinnerProps> = ({
  label = 'Loading tickets...',
  size = 'medium',
  className = '',
}) => {
  const pixelSize = size === 'small' ? 20 : size === 'large' ? 44 : 32;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`ui-spinner-container ${className}`}
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '32px 16px',
        gap: '12px',
      }}
    >
      <div
        style={{
          width: `${pixelSize}px`,
          height: `${pixelSize}px`,
          border: '3px solid #e2e8f0',
          borderTopColor: '#2563eb',
          borderRadius: '50%',
          animation: 'spin 0.8s linear infinite',
        }}
      />
      <span
        style={{
          fontSize: '0.875rem',
          color: '#64748b',
          fontWeight: 500,
        }}
      >
        {label}
      </span>
    </div>
  );
};
