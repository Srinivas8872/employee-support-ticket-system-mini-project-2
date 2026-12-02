import { useCallback, useEffect, useState, type FC } from 'react';
import { getTicketById } from '../services/ticketService.ts';
import { getComments } from '../services/commentService.ts';
import { getUsers } from '../services/userService.ts';
import { ApiError } from '../services/api.ts';
import type { Ticket } from '../types/ticket.ts';
import type { Comment } from '../types/comment.ts';
import type { User } from '../types/user.ts';
import type { AppView } from '../types/knowledgeBase.ts';
import { Header } from '../components/layout/Header.tsx';
import { PageContainer } from '../components/layout/PageContainer.tsx';
import { Badge } from '../components/common/Badge.tsx';
import { Button } from '../components/common/Button.tsx';
import { Spinner } from '../components/common/Spinner.tsx';
import { Alert } from '../components/common/Alert.tsx';
import { TicketStatusControl } from '../components/tickets/TicketStatusControl.tsx';
import { CommentList } from '../components/comments/CommentList.tsx';
import { CommentForm } from '../components/comments/CommentForm.tsx';

interface TicketDetailPageProps {
  ticketId: number;
  onBack: () => void;
  currentUser?: User | null;
  onLogout?: () => void;
  onNavigate?: (view: AppView) => void;
}

function formatDate(isoString?: string): string {
  if (!isoString) return 'N/A';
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

export const TicketDetailPage: FC<TicketDetailPageProps> = ({
  ticketId,
  onBack,
  currentUser,
  onLogout,
  onNavigate,
}) => {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [isLoadingTicket, setIsLoadingTicket] = useState<boolean>(true);
  const [ticketError, setTicketError] = useState<string | null>(null);

  // Users lookup
  const [users, setUsers] = useState<User[]>([]);

  // Comments
  const [comments, setComments] = useState<Comment[]>([]);
  const [isLoadingComments, setIsLoadingComments] = useState<boolean>(true);
  const [commentsError, setCommentsError] = useState<string | null>(null);

  // Load ticket details
  const loadTicket = useCallback(async () => {
    setIsLoadingTicket(true);
    setTicketError(null);

    try {
      const data = await getTicketById(ticketId);
      setTicket(data);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setTicketError(err.message);
      } else if (err instanceof Error) {
        setTicketError(err.message);
      } else {
        setTicketError('Failed to load ticket details.');
      }
    } finally {
      setIsLoadingTicket(false);
    }
  }, [ticketId]);

  // Load comments
  const loadComments = useCallback(async () => {
    setIsLoadingComments(true);
    setCommentsError(null);

    try {
      const data = await getComments(ticketId);
      setComments(data);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setCommentsError(err.message);
      } else if (err instanceof Error) {
        setCommentsError(err.message);
      } else {
        setCommentsError('Failed to load comments.');
      }
    } finally {
      setIsLoadingComments(false);
    }
  }, [ticketId]);

  // Initial fetch for ticket and users
  useEffect(() => {
    let isCancelled = false;

    const initData = async () => {
      try {
        const [ticketData, usersData] = await Promise.all([
          getTicketById(ticketId),
          getUsers().catch(() => [] as User[]),
        ]);

        if (!isCancelled) {
          setTicket(ticketData);
          setUsers(usersData);
          setTicketError(null);
        }
      } catch (err: unknown) {
        if (!isCancelled) {
          if (err instanceof ApiError) {
            setTicketError(err.message);
          } else if (err instanceof Error) {
            setTicketError(err.message);
          } else {
            setTicketError('Failed to load ticket details.');
          }
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingTicket(false);
        }
      }
    };

    initData();

    return () => {
      isCancelled = true;
    };
  }, [ticketId]);

  // Fetch comments
  useEffect(() => {
    let isCancelled = false;

    const fetchCommentsData = async () => {
      try {
        const commentsData = await getComments(ticketId);
        if (!isCancelled) {
          setComments(commentsData);
          setCommentsError(null);
        }
      } catch (err: unknown) {
        if (!isCancelled) {
          if (err instanceof ApiError) {
            setCommentsError(err.message);
          } else if (err instanceof Error) {
            setCommentsError(err.message);
          } else {
            setCommentsError('Failed to load comments.');
          }
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingComments(false);
        }
      }
    };

    fetchCommentsData();

    return () => {
      isCancelled = true;
    };
  }, [ticketId]);

  const handleStatusUpdated = (updated: Ticket) => {
    setTicket(updated);
  };

  const handleCommentAdded = (newComment: Comment) => {
    setComments((prev) => [...prev, newComment]);
  };

  const requester = ticket ? users.find((u) => u.id === ticket.user_id) : undefined;

  return (
    <div style={{ backgroundColor: '#f8fafc', minHeight: '100vh', width: '100%' }}>
      <Header
        currentUser={currentUser}
        onLogout={onLogout}
        activeView="tickets"
        onNavigate={onNavigate}
      />

      <PageContainer>
        {/* Navigation & Back Action */}
        <div style={{ marginBottom: '20px' }}>
          <Button
            type="button"
            variant="outline"
            onClick={onBack}
            style={{ padding: '6px 14px', fontSize: '0.875rem' }}
          >
            ← Back to Tickets
          </Button>
        </div>

        {/* Loading Ticket State */}
        {isLoadingTicket ? (
          <Spinner label="Loading ticket details..." size="large" />
        ) : ticketError ? (
          <Alert
            type="error"
            title="Unable to open ticket"
            message={ticketError}
            onRetry={loadTicket}
            actionText="Try Again"
          />
        ) : !ticket ? (
          <Alert
            type="warning"
            title="Ticket Not Found"
            message={`Ticket #${ticketId} could not be found or has been deleted.`}
          />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
            {/* Ticket Header & Details Card */}
            <article
              style={{
                backgroundColor: '#ffffff',
                border: '1px solid #e2e8f0',
                borderRadius: '10px',
                padding: '24px',
                boxShadow: '0 1px 3px 0 rgba(0, 0, 0, 0.05)',
                display: 'flex',
                flexDirection: 'column',
                gap: '16px',
              }}
              aria-labelledby="ticket-detail-title"
            >
              {/* Badges & Meta */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: '12px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span
                    style={{
                      fontSize: '0.875rem',
                      fontWeight: 700,
                      color: '#475569',
                      backgroundColor: '#f1f5f9',
                      padding: '4px 10px',
                      borderRadius: '6px',
                    }}
                  >
                    Ticket #{ticket.id}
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

              {/* Title */}
              <h1
                id="ticket-detail-title"
                style={{
                  margin: 0,
                  fontSize: '1.5rem',
                  fontWeight: 700,
                  color: '#0f172a',
                  lineHeight: 1.3,
                }}
              >
                {ticket.title}
              </h1>

              {/* Description */}
              <div
                style={{
                  backgroundColor: '#f8fafc',
                  border: '1px solid #f1f5f9',
                  borderRadius: '8px',
                  padding: '16px',
                }}
              >
                <span
                  style={{
                    display: 'block',
                    fontSize: '0.75rem',
                    fontWeight: 600,
                    color: '#64748b',
                    marginBottom: '6px',
                    textTransform: 'uppercase',
                    letterSpacing: '0.05em',
                  }}
                >
                  Description
                </span>
                <p
                  style={{
                    margin: 0,
                    fontSize: '0.9375rem',
                    color: ticket.description ? '#334155' : '#94a3b8',
                    fontStyle: ticket.description ? 'normal' : 'italic',
                    lineHeight: 1.6,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {ticket.description?.trim() ? ticket.description : 'No description provided.'}
                </p>
              </div>

              {/* Requester & Timestamps Grid */}
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                  gap: '16px',
                  paddingTop: '16px',
                  borderTop: '1px solid #f1f5f9',
                }}
              >
                <div>
                  <span style={{ display: 'block', fontSize: '0.75rem', color: '#64748b' }}>
                    Requester
                  </span>
                  <span style={{ fontSize: '0.875rem', fontWeight: 600, color: '#1e293b' }}>
                    {requester ? (
                      <>
                        {requester.name}{' '}
                        <span style={{ fontWeight: 400, color: '#64748b' }}>
                          ({requester.email})
                        </span>
                      </>
                    ) : (
                      `User #${ticket.user_id}`
                    )}
                  </span>
                </div>

                <div>
                  <span style={{ display: 'block', fontSize: '0.75rem', color: '#64748b' }}>
                    Created At
                  </span>
                  <span style={{ fontSize: '0.875rem', fontWeight: 500, color: '#334155' }}>
                    {formatDate(ticket.created_at)}
                  </span>
                </div>

                <div>
                  <span style={{ display: 'block', fontSize: '0.75rem', color: '#64748b' }}>
                    SLA Deadline
                  </span>
                  <span
                    style={{
                      fontSize: '0.875rem',
                      fontWeight: 600,
                      color:
                        ticket.is_overdue && ticket.status !== 'resolved' && ticket.status !== 'closed'
                          ? '#991b1b'
                          : '#1e293b',
                    }}
                  >
                    {ticket.sla_deadline ? formatDate(ticket.sla_deadline) : 'N/A'}
                  </span>
                </div>

                <div>
                  <span style={{ display: 'block', fontSize: '0.75rem', color: '#64748b' }}>
                    Last Updated
                  </span>
                  <span style={{ fontSize: '0.875rem', fontWeight: 500, color: '#334155' }}>
                    {formatDate(ticket.updated_at)}
                  </span>
                </div>
              </div>

              {/* Status Management Section */}
              <div
                style={{
                  paddingTop: '16px',
                  borderTop: '1px solid #f1f5f9',
                }}
              >
                <TicketStatusControl
                  ticket={ticket}
                  onStatusUpdated={handleStatusUpdated}
                />
              </div>
            </article>

            {/* Comments Section */}
            <section
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '16px',
              }}
              aria-label="Ticket comments and updates"
            >
              <h2
                style={{
                  margin: 0,
                  fontSize: '1.25rem',
                  fontWeight: 700,
                  color: '#0f172a',
                }}
              >
                Discussion &amp; Updates ({comments.length})
              </h2>

              {/* Add Comment Form */}
              <CommentForm
                ticketId={ticket.id}
                users={users}
                onCommentAdded={handleCommentAdded}
              />

              {/* Existing Comments List */}
              <CommentList
                comments={comments}
                users={users}
                isLoading={isLoadingComments}
                error={commentsError}
                onRetry={loadComments}
              />
            </section>
          </div>
        )}
      </PageContainer>
    </div>
  );
};
