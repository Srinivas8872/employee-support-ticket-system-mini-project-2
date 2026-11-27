import type { ChangeEvent, FC } from 'react';
import type { TicketPriority, TicketStatus } from '../../types/ticket.ts';
import { Button } from '../common/Button.tsx';

interface TicketFiltersProps {
  status: TicketStatus | '';
  priority: TicketPriority | '';
  searchTerm: string;
  onStatusChange: (status: TicketStatus | '') => void;
  onPriorityChange: (priority: TicketPriority | '') => void;
  onSearchChange: (search: string) => void;
  onReset: () => void;
  isFiltered: boolean;
}

export const TicketFilters: FC<TicketFiltersProps> = ({
  status,
  priority,
  searchTerm,
  onStatusChange,
  onPriorityChange,
  onSearchChange,
  onReset,
  isFiltered,
}) => {
  const handleStatusChange = (e: ChangeEvent<HTMLSelectElement>) => {
    onStatusChange(e.target.value as TicketStatus | '');
  };

  const handlePriorityChange = (e: ChangeEvent<HTMLSelectElement>) => {
    onPriorityChange(e.target.value as TicketPriority | '');
  };

  const handleSearchChange = (e: ChangeEvent<HTMLInputElement>) => {
    onSearchChange(e.target.value);
  };

  return (
    <section
      aria-label="Ticket filters and search"
      style={{
        backgroundColor: '#ffffff',
        border: '1px solid #e2e8f0',
        borderRadius: '10px',
        padding: '20px',
        marginBottom: '24px',
        boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.04)',
      }}
    >
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
          gap: '16px',
          alignItems: 'end',
        }}
      >
        {/* Client-side Search */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <label
            htmlFor="ticket-search"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#334155',
            }}
          >
            Search Tickets
          </label>
          <input
            id="ticket-search"
            type="search"
            value={searchTerm}
            onChange={handleSearchChange}
            placeholder="Search by title or description..."
            aria-label="Search tickets by title or description"
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
            }}
          />
        </div>

        {/* Status Filter (Backend parameter) */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <label
            htmlFor="filter-status"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#334155',
            }}
          >
            Filter by Status
          </label>
          <select
            id="filter-status"
            value={status}
            onChange={handleStatusChange}
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
              cursor: 'pointer',
            }}
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>
        </div>

        {/* Priority Filter (Backend parameter) */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
          <label
            htmlFor="filter-priority"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#334155',
            }}
          >
            Filter by Priority
          </label>
          <select
            id="filter-priority"
            value={priority}
            onChange={handlePriorityChange}
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
              cursor: 'pointer',
            }}
          >
            <option value="">All Priorities</option>
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
          </select>
        </div>

        {/* Reset Filters Button */}
        {isFiltered && (
          <div>
            <Button
              type="button"
              variant="secondary"
              onClick={onReset}
              style={{
                width: '100%',
                padding: '9px 16px',
              }}
            >
              Clear Filters
            </Button>
          </div>
        )}
      </div>
    </section>
  );
};
