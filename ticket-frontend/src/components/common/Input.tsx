import type { FC, InputHTMLAttributes } from 'react';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  id: string;
  helperText?: string;
  error?: string;
}

export const Input: FC<InputProps> = ({
  label,
  id,
  helperText,
  error,
  className = '',
  style,
  ...rest
}) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
      <label
        htmlFor={id}
        style={{
          fontSize: '0.875rem',
          fontWeight: 600,
          color: '#334155',
          textAlign: 'left',
        }}
      >
        {label}
      </label>
      <input
        id={id}
        {...rest}
        className={`ui-input ${className}`}
        style={{
          padding: '8px 12px',
          fontSize: '0.875rem',
          borderRadius: '6px',
          border: error ? '1px solid #ef4444' : '1px solid #cbd5e1',
          outline: 'none',
          backgroundColor: '#ffffff',
          color: '#0f172a',
          transition: 'border-color 0.15s ease, box-shadow 0.15s ease',
          ...style,
        }}
      />
      {error ? (
        <span style={{ fontSize: '0.75rem', color: '#dc2626', textAlign: 'left' }}>
          {error}
        </span>
      ) : helperText ? (
        <span style={{ fontSize: '0.75rem', color: '#64748b', textAlign: 'left' }}>
          {helperText}
        </span>
      ) : null}
    </div>
  );
};
