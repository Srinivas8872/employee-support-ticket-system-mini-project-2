import type { FC } from 'react';

export const Header: FC = () => {
  return (
    <header
      style={{
        backgroundColor: '#ffffff',
        borderBottom: '1px solid #e2e8f0',
        padding: '16px 24px',
        position: 'sticky',
        top: 0,
        zIndex: 20,
        boxShadow: '0 1px 3px 0 rgba(0, 0, 0, 0.05)',
      }}
    >
      <div
        style={{
          maxWidth: '1200px',
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '36px',
              height: '36px',
              borderRadius: '8px',
              backgroundColor: '#2563eb',
              color: '#ffffff',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 700,
              fontSize: '1.125rem',
            }}
            aria-hidden="true"
          >
            SP
          </div>
          <div style={{ textAlign: 'left' }}>
            <span
              style={{
                display: 'block',
                fontWeight: 700,
                fontSize: '1.125rem',
                color: '#0f172a',
                lineHeight: 1.2,
              }}
            >
              SupportPortal
            </span>
            <span style={{ fontSize: '0.75rem', color: '#475569' }}>
              Employee IT & Facility Support Management
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '0.8125rem',
              color: '#065f46',
              backgroundColor: '#ecfdf5',
              padding: '4px 10px',
              borderRadius: '9999px',
              border: '1px solid #a7f3d0',
              fontWeight: 600,
            }}
          >
            <span
              style={{
                width: '6px',
                height: '6px',
                borderRadius: '50%',
                backgroundColor: '#059669',
              }}
              aria-hidden="true"
            />
            Connected to API
          </span>
        </div>
      </div>
    </header>
  );
};
