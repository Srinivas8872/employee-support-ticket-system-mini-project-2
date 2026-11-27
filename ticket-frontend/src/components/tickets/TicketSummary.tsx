import type { FC } from 'react';
import type { Ticket } from '../../types/ticket.ts';

interface TicketSummaryProps {
  totalLoaded: number;
  backendTotal?: number;
  tickets: Ticket[];
}

export const TicketSummary: FC<TicketSummaryProps> = ({
  totalLoaded,
  backendTotal,
  tickets,
}) => {
  const counts = tickets.reduce(
    (acc, ticket) => {
      acc[ticket.status] = (acc[ticket.status] || 0) + 1;
      return acc;
    },
    {
      open: 0,
      in_progress: 0,
      resolved: 0,
      closed: 0,
    } as Record<string, number>
  );

  const activeTickets = tickets.filter(
    (t) => t.status === 'open' || t.status === 'in_progress'
  );
  const activeWithinSlaCount = activeTickets.filter((t) => !t.is_overdue).length;
  const activeOverdueCount = activeTickets.filter((t) => t.is_overdue).length;

  const statItems = [
    {
      label: 'Total Tickets',
      count: backendTotal !== undefined ? backendTotal : totalLoaded,
      sublabel: backendTotal !== undefined ? `${totalLoaded} loaded` : 'Loaded',
      color: '#2563eb',
      bg: '#eff6ff',
      border: '#bfdbfe',
    },
    {
      label: 'Active Within SLA',
      count: activeWithinSlaCount,
      sublabel: 'On schedule',
      color: '#047857',
      bg: '#ecfdf5',
      border: '#a7f3d0',
    },
    {
      label: 'Active Overdue',
      count: activeOverdueCount,
      sublabel: 'SLA breached',
      color: '#b91c1c',
      bg: '#fef2f2',
      border: '#fecaca',
    },
    {
      label: 'Open',
      count: counts.open,
      sublabel: 'Awaiting review',
      color: '#166534',
      bg: '#f0fdf4',
      border: '#bbf7d0',
    },
    {
      label: 'In Progress',
      count: counts.in_progress,
      sublabel: 'Being addressed',
      color: '#1d4ed8',
      bg: '#eff6ff',
      border: '#bfdbfe',
    },
    {
      label: 'Resolved',
      count: counts.resolved,
      sublabel: 'Solution provided',
      color: '#6b21a8',
      bg: '#faf5ff',
      border: '#e9d5ff',
    },
    {
      label: 'Closed',
      count: counts.closed,
      sublabel: 'Archived',
      color: '#374151',
      bg: '#f3f4f6',
      border: '#e5e7eb',
    },
  ];

  return (
    <section
      aria-label="Ticket statistics summary"
      style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
        gap: '16px',
        marginBottom: '24px',
      }}
    >
      <h2 className="sr-only">Dashboard Summary Statistics</h2>
      {statItems.map((item) => (
        <div
          key={item.label}
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #e2e8f0',
            borderRadius: '10px',
            padding: '16px 20px',
            display: 'flex',
            flexDirection: 'column',
            gap: '4px',
            boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.04)',
          }}
        >
          <span style={{ fontSize: '0.8125rem', fontWeight: 600, color: '#334155' }}>
            {item.label}
          </span>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: '8px' }}>
            <span
              style={{
                fontSize: '1.75rem',
                fontWeight: 700,
                color: item.color,
                lineHeight: 1,
              }}
            >
              {item.count}
            </span>
          </div>
          <span style={{ fontSize: '0.75rem', color: '#475569', fontWeight: 500 }}>
            {item.sublabel}
          </span>
        </div>
      ))}
    </section>
  );
};
