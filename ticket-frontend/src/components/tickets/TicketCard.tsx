import type { FC } from 'react';
import type { Ticket } from '../../types/ticket.ts';
import { Badge } from '../common/Badge.tsx';

interface TicketCardProps {
  ticket: Ticket;
  onSelect?: (ticketId: number) => void;
}

function formatDate(isoString: string): string {
  try {
    const d = new Date(isoString);
    if (isNaN(d.getTime())) return isoString;
    return new Intl.DateTimeFormat('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    }).format(d);
  } catch {
    return isoString;
  }
}

export const TicketCard: FC<TicketCardProps> = ({ ticket, onSelect }) => {
  return (
    <article
      tabIndex={0}
      aria-labelledby={`ticket-title-${ticket.id}`}
      onClick={() => onSelect?.(ticket.id)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect?.(ticket.id);
        }
      }}
      style={{
        backgroundColor: '#ffffff',
        border: '1px solid #e2e8f0',
        borderRadius: '10px',
        padding: '20px',
        display: 'flex',
        flexDirection: 'column',
        gap: '12px',
        transition: 'border-color 0.15s ease, box-shadow 0.15s ease',
        boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.05)',
        outlineOffset: '2px',
        cursor: onSelect ? 'pointer' : 'default',
      }}
      className="ticket-card"
    >
      {/* Top row: ID, category, priority, status */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '8px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span
            style={{
              fontSize: '0.8125rem',
              fontWeight: 700,
              color: '#1e293b',
              backgroundColor: '#f1f5f9',
              padding: '2px 8px',
              borderRadius: '4px',
            }}
          >
            #{ticket.id}
          </span>
          <Badge variant="category">{ticket.category}</Badge>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <Badge variant={ticket.priority}>{ticket.priority.toUpperCase()}</Badge>
          <Badge variant={ticket.status}>
            {ticket.status.replace('_', ' ').toUpperCase()}
          </Badge>
          {ticket.status !== 'resolved' && ticket.status !== 'closed' ? (
            ticket.is_overdue ? (
              <Badge variant="overdue">OVERDUE</Badge>
            ) : (
              <Badge variant="within_sla">WITHIN SLA</Badge>
            )
          ) : (
            <Badge variant="default">SLA MET</Badge>
          )}
        </div>
      </div>

      {/* SLA Deadline Information */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: '0.8125rem',
          backgroundColor:
            ticket.is_overdue && ticket.status !== 'resolved' && ticket.status !== 'closed'
              ? '#fef2f2'
              : '#f8fafc',
          border: `1px solid ${
            ticket.is_overdue && ticket.status !== 'resolved' && ticket.status !== 'closed'
              ? '#fecaca'
              : '#e2e8f0'
          }`,
          padding: '6px 10px',
          borderRadius: '6px',
        }}
      >
        <span style={{ color: '#475569', fontWeight: 500 }}>
          SLA Deadline:
        </span>
        <strong
          style={{
            color:
              ticket.is_overdue && ticket.status !== 'resolved' && ticket.status !== 'closed'
                ? '#991b1b'
                : '#1e293b',
          }}
        >
          {ticket.sla_deadline ? formatDate(ticket.sla_deadline) : 'N/A'}
        </strong>
      </div>

      {/* Ticket Title */}
      <h2
        id={`ticket-title-${ticket.id}`}
        style={{
          margin: 0,
          fontSize: '1.0625rem',
          fontWeight: 600,
          color: '#0f172a',
          lineHeight: 1.4,
        }}
      >
        {ticket.title}
      </h2>

      {/* Ticket Description */}
      <p
        style={{
          margin: 0,
          fontSize: '0.875rem',
          color: ticket.description ? '#334155' : '#475569',
          fontStyle: ticket.description ? 'normal' : 'italic',
          lineHeight: 1.5,
          overflow: 'hidden',
          display: '-webkit-box',
          WebkitLineClamp: 2,
          WebkitBoxOrient: 'vertical',
        }}
      >
        {ticket.description?.trim() ? ticket.description : 'No description provided.'}
      </p>

      {/* Footer Info: User ID & Creation Date */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          paddingTop: '10px',
          borderTop: '1px solid #f1f5f9',
          fontSize: '0.75rem',
          color: '#334155',
          flexWrap: 'wrap',
          gap: '6px',
        }}
      >
        <span>
          Created by User ID: <strong>{ticket.user_id}</strong>
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <time dateTime={ticket.created_at}>
            Created: {formatDate(ticket.created_at)}
          </time>
          {onSelect && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSelect(ticket.id);
              }}
              style={{
                background: 'none',
                border: 'none',
                color: '#1d4ed8',
                fontWeight: 600,
                fontSize: '0.75rem',
                cursor: 'pointer',
                padding: '2px 4px',
                textDecoration: 'underline',
              }}
            >
              View Details →
            </button>
          )}
        </div>
      </div>
    </article>
  );
};
