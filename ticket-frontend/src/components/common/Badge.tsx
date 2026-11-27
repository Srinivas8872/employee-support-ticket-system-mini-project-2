import type { FC, ReactNode } from 'react';
import type { TicketPriority, TicketStatus } from '../../types/ticket.ts';

export type BadgeVariant = TicketPriority | TicketStatus | 'default' | 'category' | 'overdue' | 'within_sla';

interface BadgeProps {
  variant: BadgeVariant;
  children: ReactNode;
  className?: string;
}

const BADGE_CONFIG: Record<
  BadgeVariant,
  { labelPrefix: string; bg: string; text: string; border: string }
> = {
  // Priorities
  low: {
    labelPrefix: '● Low: ',
    bg: '#eff6ff',
    text: '#1e40af',
    border: '#bfdbfe',
  },
  medium: {
    labelPrefix: '▲ Med: ',
    bg: '#fefce8',
    text: '#713f12',
    border: '#fde047',
  },
  high: {
    labelPrefix: '⚡ High: ',
    bg: '#fef2f2',
    text: '#991b1b',
    border: '#fecaca',
  },

  // Statuses
  open: {
    labelPrefix: '○ Open: ',
    bg: '#f0fdf4',
    text: '#166534',
    border: '#bbf7d0',
  },
  in_progress: {
    labelPrefix: '◐ In Progress: ',
    bg: '#eff6ff',
    text: '#1d4ed8',
    border: '#bfdbfe',
  },
  resolved: {
    labelPrefix: '✔ Resolved: ',
    bg: '#f5f3ff',
    text: '#5b21b6',
    border: '#ddd6fe',
  },
  closed: {
    labelPrefix: '✕ Closed: ',
    bg: '#f3f4f6',
    text: '#374151',
    border: '#d1d5db',
  },

  // Defaults
  category: {
    labelPrefix: '🏷️ ',
    bg: '#f8fafc',
    text: '#1e293b',
    border: '#e2e8f0',
  },
  overdue: {
    labelPrefix: '⚠️ ',
    bg: '#fee2e2',
    text: '#991b1b',
    border: '#fca5a5',
  },
  within_sla: {
    labelPrefix: '⏱️ ',
    bg: '#ecfdf5',
    text: '#065f46',
    border: '#a7f3d0',
  },
  default: {
    labelPrefix: '',
    bg: '#f1f5f9',
    text: '#1e293b',
    border: '#cbd5e1',
  },
};

export const Badge: FC<BadgeProps> = ({ variant, children, className = '' }) => {
  const config = BADGE_CONFIG[variant] || BADGE_CONFIG.default;

  return (
    <span
      className={`inline-badge ${className}`}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '4px',
        padding: '3px 8px',
        borderRadius: '9999px',
        fontSize: '0.75rem',
        fontWeight: 600,
        lineHeight: 1.2,
        backgroundColor: config.bg,
        color: config.text,
        border: `1px solid ${config.border}`,
        whiteSpace: 'nowrap',
      }}
    >
      <span aria-hidden="true" style={{ fontSize: '0.7rem' }}>
        {config.labelPrefix}
      </span>
      <span>{children}</span>
    </span>
  );
};
