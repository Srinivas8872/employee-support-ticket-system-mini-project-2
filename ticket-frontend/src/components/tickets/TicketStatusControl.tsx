import { useState, type ChangeEvent, type FC } from 'react';
import { updateTicket } from '../../services/ticketService.ts';
import { ApiError } from '../../services/api.ts';
import type { Ticket, TicketPriority, TicketStatus } from '../../types/ticket.ts';
import { Alert } from '../common/Alert.tsx';

interface TicketStatusControlProps {
  ticket: Ticket;
  onStatusUpdated: (updatedTicket: Ticket) => void;
}

const STATUS_OPTIONS: { value: TicketStatus; label: string }[] = [
  { value: 'open', label: 'Open' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'closed', label: 'Closed' },
];

const PRIORITY_OPTIONS: { value: TicketPriority; label: string }[] = [
  { value: 'low', label: 'Low (72h SLA)' },
  { value: 'medium', label: 'Medium (24h SLA)' },
  { value: 'high', label: 'High (4h SLA)' },
];

export const TicketStatusControl: FC<TicketStatusControlProps> = ({
  ticket,
  onStatusUpdated,
}) => {
  const [isUpdating, setIsUpdating] = useState<boolean>(false);
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [updateSuccess, setUpdateSuccess] = useState<string | null>(null);

  const handleStatusChange = async (e: ChangeEvent<HTMLSelectElement>) => {
    const nextStatus = e.target.value as TicketStatus;
    if (nextStatus === ticket.status || isUpdating) {
      return;
    }

    setIsUpdating(true);
    setUpdateError(null);
    setUpdateSuccess(null);

    try {
      const updated = await updateTicket(ticket.id, { status: nextStatus });
      onStatusUpdated(updated);
      setUpdateSuccess(`Status successfully updated to "${nextStatus.replace('_', ' ').toUpperCase()}".`);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setUpdateError(err.message);
      } else if (err instanceof Error) {
        setUpdateError(err.message);
      } else {
        setUpdateError('Failed to update status. Please try again.');
      }
    } finally {
      setIsUpdating(false);
    }
  };

  const handlePriorityChange = async (e: ChangeEvent<HTMLSelectElement>) => {
    const nextPriority = e.target.value as TicketPriority;
    if (nextPriority === ticket.priority || isUpdating) {
      return;
    }

    setIsUpdating(true);
    setUpdateError(null);
    setUpdateSuccess(null);

    try {
      const updated = await updateTicket(ticket.id, { priority: nextPriority });
      onStatusUpdated(updated);
      setUpdateSuccess(`Priority updated to "${nextPriority.toUpperCase()}". SLA deadline recalculated.`);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setUpdateError(err.message);
      } else if (err instanceof Error) {
        setUpdateError(err.message);
      } else {
        setUpdateError('Failed to update priority. Please try again.');
      }
    } finally {
      setIsUpdating(false);
    }
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '12px',
      }}
      aria-label="Ticket controls"
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '20px', flexWrap: 'wrap' }}>
        {/* Status Control */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label
            htmlFor={`status-select-${ticket.id}`}
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#1e293b',
            }}
          >
            Change Status:
          </label>
          <select
            id={`status-select-${ticket.id}`}
            value={ticket.status}
            onChange={handleStatusChange}
            disabled={isUpdating}
            style={{
              padding: '6px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: isUpdating ? '#f1f5f9' : '#ffffff',
              color: '#0f172a',
              cursor: isUpdating ? 'not-allowed' : 'pointer',
              fontWeight: 500,
            }}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Priority Control (SLA Recalculation) */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <label
            htmlFor={`priority-select-${ticket.id}`}
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#1e293b',
            }}
          >
            Change Priority:
          </label>
          <select
            id={`priority-select-${ticket.id}`}
            value={ticket.priority}
            onChange={handlePriorityChange}
            disabled={isUpdating}
            style={{
              padding: '6px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: isUpdating ? '#f1f5f9' : '#ffffff',
              color: '#0f172a',
              cursor: isUpdating ? 'not-allowed' : 'pointer',
              fontWeight: 500,
            }}
          >
            {PRIORITY_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {isUpdating && (
          <span style={{ fontSize: '0.8125rem', color: '#64748b' }}>
            Updating ticket...
          </span>
        )}
      </div>

      {updateSuccess && (
        <span
          role="status"
          aria-live="polite"
          style={{
            fontSize: '0.75rem',
            color: '#166534',
            backgroundColor: '#f0fdf4',
            border: '1px solid #bbf7d0',
            padding: '4px 8px',
            borderRadius: '4px',
            alignSelf: 'flex-start',
          }}
        >
          ✓ {updateSuccess}
        </span>
      )}

      {updateError && (
        <Alert
          type="error"
          message={updateError}
        />
      )}
    </div>
  );
};
