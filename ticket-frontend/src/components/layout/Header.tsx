import type { FC } from 'react';
import type { User } from '../../types/user.ts';
import type { AppView } from '../../types/knowledgeBase.ts';
import { getUser } from '../../services/authService.ts';
import { Button } from '../common/Button.tsx';

interface HeaderProps {
  currentUser?: User | null;
  onLogout?: () => void;
  activeView?: AppView;
  onNavigate?: (view: AppView) => void;
}

export const Header: FC<HeaderProps> = ({
  currentUser,
  onLogout,
  activeView = 'tickets',
  onNavigate,
}) => {
  const user = currentUser !== undefined ? currentUser : getUser();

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

        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap' }}>
          {user && onNavigate && (
            <nav aria-label="Primary" style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <button
                id="nav-tickets-button"
                type="button"
                aria-current={activeView === 'tickets' ? 'page' : undefined}
                onClick={() => onNavigate('tickets')}
                style={{
                  padding: '6px 12px',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  borderRadius: '6px',
                  cursor: 'pointer',
                  border: activeView === 'tickets' ? '1px solid #1d4ed8' : '1px solid #cbd5e1',
                  backgroundColor: activeView === 'tickets' ? '#eff6ff' : '#ffffff',
                  color: activeView === 'tickets' ? '#1d4ed8' : '#334155',
                }}
              >
                Tickets
              </button>
              <button
                id="nav-kb-search-button"
                type="button"
                aria-current={activeView === 'knowledge-base' ? 'page' : undefined}
                onClick={() => onNavigate('knowledge-base')}
                style={{
                  padding: '6px 12px',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  borderRadius: '6px',
                  cursor: 'pointer',
                  border: activeView === 'knowledge-base' ? '1px solid #1d4ed8' : '1px solid #cbd5e1',
                  backgroundColor: activeView === 'knowledge-base' ? '#eff6ff' : '#ffffff',
                  color: activeView === 'knowledge-base' ? '#1d4ed8' : '#334155',
                }}
              >
                Knowledge Base Search
              </button>
            </nav>
          )}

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

          {user && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <div style={{ textAlign: 'right' }}>
                <span
                  id="user-display-name"
                  style={{
                    display: 'block',
                    fontSize: '0.875rem',
                    fontWeight: 600,
                    color: '#0f172a',
                    lineHeight: 1.2,
                  }}
                >
                  {user.name}
                </span>
                <span
                  id="user-role-badge"
                  style={{
                    display: 'inline-block',
                    fontSize: '0.75rem',
                    fontWeight: 500,
                    color: user.role === 'support_staff' ? '#7c2d12' : '#1e40af',
                    backgroundColor: user.role === 'support_staff' ? '#ffedd5' : '#dbeafe',
                    padding: '1px 6px',
                    borderRadius: '4px',
                  }}
                >
                  {user.role === 'support_staff' ? 'Support Staff' : 'Employee'}
                </span>
              </div>

              {onLogout && (
                <Button
                  id="user-logout-button"
                  type="button"
                  variant="outline"
                  onClick={onLogout}
                  style={{ padding: '6px 12px', fontSize: '0.8125rem' }}
                >
                  Sign Out
                </Button>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
