import type { FC } from 'react';
import type { Ticket } from '../../types/ticket.ts';
import { TicketCard } from './TicketCard.tsx';
import { Button } from '../common/Button.tsx';

interface TicketListProps {
  tickets: Ticket[];
  totalRawCount: number;
  isFiltered: boolean;
  onClearFilters: () => void;
  onSelectTicket?: (ticketId: number) => void;
}

export const TicketList: FC<TicketListProps> = ({
  tickets,
  totalRawCount,
  isFiltered,
  onClearFilters,
  onSelectTicket,
}) => {
  // Case 1: True empty state (no tickets exist on server)
  if (totalRawCount === 0) {
    return (
      <div
        style={{
          backgroundColor: '#ffffff',
          border: '1px dashed #cbd5e1',
          borderRadius: '12px',
          padding: '48px 24px',
          textAlign: 'center',
          marginTop: '16px',
        }}
      >
        <div
          style={{
            width: '48px',
            height: '48px',
            borderRadius: '50%',
            backgroundColor: '#f1f5f9',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '1.5rem',
            marginBottom: '16px',
          }}
          aria-hidden="true"
        >
          📋
        </div>
        <h3
          style={{
            margin: '0 0 8px 0',
            fontSize: '1.125rem',
            fontWeight: 600,
            color: '#1e293b',
          }}
        >
          No Tickets Found
        </h3>
        <p
          style={{
            margin: '0 auto',
            maxWidth: '420px',
            fontSize: '0.875rem',
            color: '#64748b',
            lineHeight: 1.5,
          }}
        >
          There are currently no employee support tickets in the system. When new tickets are submitted, they will appear here.
        </p>
      </div>
    );
  }

  // Case 2: Filtered empty state (tickets exist, but none match filters/search)
  if (tickets.length === 0 && isFiltered) {
    return (
      <div
        style={{
          backgroundColor: '#ffffff',
          border: '1px solid #e2e8f0',
          borderRadius: '12px',
          padding: '40px 24px',
          textAlign: 'center',
          marginTop: '16px',
        }}
      >
        <div
          style={{
            width: '44px',
            height: '44px',
            borderRadius: '50%',
            backgroundColor: '#fef3c7',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: '1.25rem',
            marginBottom: '12px',
          }}
          aria-hidden="true"
        >
          🔍
        </div>
        <h3
          style={{
            margin: '0 0 6px 0',
            fontSize: '1.0625rem',
            fontWeight: 600,
            color: '#1e293b',
          }}
        >
          No Matching Tickets
        </h3>
        <p
          style={{
            margin: '0 0 16px 0',
            fontSize: '0.875rem',
            color: '#64748b',
          }}
        >
          No tickets matched your current search and filter criteria.
        </p>
        <Button type="button" variant="outline" onClick={onClearFilters}>
          Clear All Filters
        </Button>
      </div>
    );
  }

  // Case 3: List of tickets
  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '16px',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          fontSize: '0.875rem',
          color: '#64748b',
          padding: '0 4px',
        }}
      >
        <span>
          Showing <strong>{tickets.length}</strong> ticket{tickets.length === 1 ? '' : 's'}
        </span>
      </div>

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
        }}
        aria-label="Support tickets list"
      >
        {tickets.map((ticket) => (
          <TicketCard
            key={ticket.id}
            ticket={ticket}
            onSelect={onSelectTicket}
          />
        ))}
      </div>
    </div>
  );
};
