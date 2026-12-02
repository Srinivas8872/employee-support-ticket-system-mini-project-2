import { useCallback, useEffect, useMemo, useState, type FC } from 'react';
import { getTickets } from '../services/ticketService.ts';
import { ApiError } from '../services/api.ts';
import type { Ticket, TicketPriority, TicketStatus } from '../types/ticket.ts';
import { Header } from '../components/layout/Header.tsx';
import { PageContainer } from '../components/layout/PageContainer.tsx';
import { TicketSummary } from '../components/tickets/TicketSummary.tsx';
import { TicketFilters } from '../components/tickets/TicketFilters.tsx';
import { TicketList } from '../components/tickets/TicketList.tsx';
import { CreateTicketForm } from '../components/tickets/CreateTicketForm.tsx';
import { Spinner } from '../components/common/Spinner.tsx';
import { Alert } from '../components/common/Alert.tsx';
import { Button } from '../components/common/Button.tsx';
import { Modal } from '../components/common/Modal.tsx';
import { RegisterUserModal } from '../components/common/RegisterUserModal.tsx';
import type { User } from '../types/user.ts';
import type { AppView } from '../types/knowledgeBase.ts';

interface TicketListPageProps {
  onSelectTicket?: (ticketId: number) => void;
  currentUser?: User | null;
  onLogout?: () => void;
  onNavigate?: (view: AppView) => void;
}

export const TicketListPage: FC<TicketListPageProps> = ({
  onSelectTicket,
  currentUser,
  onLogout,
  onNavigate,
}) => {
  // Remote tickets state
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Success message state
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Modals state
  const [isCreateModalOpen, setIsCreateModalOpen] = useState<boolean>(false);
  const [isRegisterModalOpen, setIsRegisterModalOpen] = useState<boolean>(false);

  // Filters state
  const [statusFilter, setStatusFilter] = useState<TicketStatus | ''>('');
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | ''>('');
  const [searchTerm, setSearchTerm] = useState<string>('');

  // Fetch tickets from backend based on status and priority filters
  const fetchTickets = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await getTickets({
        status: statusFilter ? statusFilter : undefined,
        priority: priorityFilter ? priorityFilter : undefined,
        limit: 100, // Fetch up to 100 tickets for dashboard overview
      });

      setTickets(response.items);
      setTotalCount(response.total);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('An unexpected error occurred while fetching support tickets.');
      }
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter, priorityFilter]);

  // Initial load and filter change trigger
  useEffect(() => {
    let isCancelled = false;

    const executeFetch = async () => {
      setIsLoading(true);
      setError(null);

      try {
        const response = await getTickets({
          status: statusFilter ? statusFilter : undefined,
          priority: priorityFilter ? priorityFilter : undefined,
          limit: 100,
        });

        if (!isCancelled) {
          setTickets(response.items);
          setTotalCount(response.total);
        }
      } catch (err: unknown) {
        if (!isCancelled) {
          if (err instanceof ApiError) {
            setError(err.message);
          } else if (err instanceof Error) {
            setError(err.message);
          } else {
            setError('An unexpected error occurred while loading tickets.');
          }
        }
      } finally {
        if (!isCancelled) {
          setIsLoading(false);
        }
      }
    };

    executeFetch();

    return () => {
      isCancelled = true;
    };
  }, [statusFilter, priorityFilter]);

  // Client-side search across loaded tickets by title or description
  const filteredTickets = useMemo(() => {
    const trimmedQuery = searchTerm.trim().toLowerCase();
    if (!trimmedQuery) {
      return tickets;
    }

    return tickets.filter((ticket) => {
      const matchesTitle = ticket.title.toLowerCase().includes(trimmedQuery);
      const matchesDesc =
        ticket.description !== null &&
        ticket.description !== undefined &&
        ticket.description.toLowerCase().includes(trimmedQuery);

      return matchesTitle || matchesDesc;
    });
  }, [tickets, searchTerm]);

  const isFiltered = Boolean(statusFilter || priorityFilter || searchTerm.trim());

  const handleResetFilters = () => {
    setStatusFilter('');
    setPriorityFilter('');
    setSearchTerm('');
  };

  const handleTicketCreated = (createdTicket: Ticket) => {
    setIsCreateModalOpen(false);
    setSuccessMessage(
      `Ticket #${createdTicket.id} ("${createdTicket.title}") was successfully created.`
    );
    fetchTickets();
  };

  return (
    <div style={{ backgroundColor: '#f8fafc', minHeight: '100vh', width: '100%' }}>
      <Header
        currentUser={currentUser}
        onLogout={onLogout}
        activeView="tickets"
        onNavigate={onNavigate}
      />

      <PageContainer>
        {/* Dashboard Title & Actions */}
        <section
          style={{
            marginBottom: '24px',
            display: 'flex',
            alignItems: 'flex-start',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '16px',
          }}
        >
          <div>
            <h1
              style={{
                margin: '0 0 6px 0',
                fontSize: '1.75rem',
                fontWeight: 700,
                color: '#0f172a',
                letterSpacing: '-0.025em',
              }}
            >
              Support Tickets Dashboard
            </h1>
            <p
              style={{
                margin: 0,
                fontSize: '0.9375rem',
                color: '#64748b',
              }}
            >
              Review, filter, and monitor active employee helpdesk tickets in real time.
            </p>
          </div>

          <div style={{ display: 'flex', gap: '10px', alignItems: 'center', flexWrap: 'wrap' }}>
            <Button
              type="button"
              variant="outline"
              onClick={fetchTickets}
              isLoading={isLoading}
            >
              Refresh
            </Button>

            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setSuccessMessage(null);
                setIsRegisterModalOpen(true);
              }}
            >
              + Register Employee
            </Button>

            <Button
              type="button"
              variant="primary"
              onClick={() => {
                setSuccessMessage(null);
                setIsCreateModalOpen(true);
              }}
            >
              + Create Ticket
            </Button>
          </div>
        </section>

        {/* Success Alert Banner */}
        {successMessage && (
          <div
            role="status"
            aria-live="polite"
            style={{
              backgroundColor: '#f0fdf4',
              border: '1px solid #bbf7d0',
              borderRadius: '8px',
              padding: '14px 18px',
              marginBottom: '20px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <span style={{ color: '#16a34a', fontSize: '1.125rem' }} aria-hidden="true">
                ✓
              </span>
              <span style={{ fontSize: '0.875rem', fontWeight: 600, color: '#166534' }}>
                {successMessage}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSuccessMessage(null)}
              aria-label="Dismiss success message"
              style={{
                background: 'none',
                border: 'none',
                color: '#166534',
                cursor: 'pointer',
                fontSize: '1rem',
                fontWeight: 600,
                padding: '2px 6px',
              }}
            >
              ✕
            </button>
          </div>
        )}

        {/* Status Breakdown Summary Cards */}
        <TicketSummary
          totalLoaded={tickets.length}
          backendTotal={totalCount}
          tickets={tickets}
        />

        {/* Filter Controls */}
        <TicketFilters
          status={statusFilter}
          priority={priorityFilter}
          searchTerm={searchTerm}
          onStatusChange={setStatusFilter}
          onPriorityChange={setPriorityFilter}
          onSearchChange={setSearchTerm}
          onReset={handleResetFilters}
          isFiltered={isFiltered}
        />

        {/* Error State */}
        {error && (
          <Alert
            type="error"
            title="Failed to load support tickets"
            message={error}
            onRetry={fetchTickets}
            actionText="Try Again"
          />
        )}

        {/* Loading State */}
        {isLoading ? (
          <Spinner label="Loading tickets from server..." size="large" />
        ) : (
          /* Ticket List with Empty States */
          <TicketList
            tickets={filteredTickets}
            totalRawCount={tickets.length}
            isFiltered={isFiltered}
            onClearFilters={handleResetFilters}
            onSelectTicket={onSelectTicket}
          />
        )}
      </PageContainer>

      {/* Create Ticket Modal */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Create New Support Ticket"
      >
        <CreateTicketForm
          onSuccess={handleTicketCreated}
          onCancel={() => setIsCreateModalOpen(false)}
        />
      </Modal>

      {/* Standalone Employee Registration Modal */}
      <RegisterUserModal
        isOpen={isRegisterModalOpen}
        onClose={() => setIsRegisterModalOpen(false)}
        onUserRegistered={(user: User) => {
          setIsRegisterModalOpen(false);
          setSuccessMessage(`Employee ${user.name} (${user.email}) registered successfully.`);
        }}
      />
    </div>
  );
};
