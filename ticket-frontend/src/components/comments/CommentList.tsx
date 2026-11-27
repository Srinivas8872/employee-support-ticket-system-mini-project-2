import type { FC } from 'react';
import type { Comment } from '../../types/comment.ts';
import type { User } from '../../types/user.ts';
import { Spinner } from '../common/Spinner.tsx';
import { Alert } from '../common/Alert.tsx';

interface CommentListProps {
  comments: Comment[];
  users: User[];
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}

function formatCommentDate(isoString: string): string {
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

export const CommentList: FC<CommentListProps> = ({
  comments,
  users,
  isLoading,
  error,
  onRetry,
}) => {
  const userMap = new Map<number, User>(users.map((u) => [u.id, u]));

  if (isLoading) {
    return <Spinner label="Loading comments..." size="small" />;
  }

  if (error) {
    return (
      <Alert
        type="error"
        title="Failed to load comments"
        message={error}
        onRetry={onRetry}
        actionText="Retry"
      />
    );
  }

  if (comments.length === 0) {
    return (
      <div
        style={{
          padding: '24px',
          textAlign: 'center',
          backgroundColor: '#f8fafc',
          border: '1px dashed #cbd5e1',
          borderRadius: '8px',
          color: '#64748b',
          fontSize: '0.875rem',
        }}
      >
        <span style={{ fontSize: '1.25rem', display: 'block', marginBottom: '6px' }}>💬</span>
        No comments have been posted to this ticket yet.
      </div>
    );
  }

  return (
    <div
      style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}
      aria-label="Ticket comments list"
    >
      {comments.map((comment) => {
        const author = userMap.get(comment.user_id);
        const authorLabel = author
          ? `${author.name} (${author.role.replace('_', ' ')})`
          : `User #${comment.user_id}`;

        return (
          <article
            key={comment.id}
            tabIndex={0}
            style={{
              backgroundColor: '#ffffff',
              border: '1px solid #e2e8f0',
              borderRadius: '8px',
              padding: '16px',
              display: 'flex',
              flexDirection: 'column',
              gap: '8px',
              boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.03)',
            }}
          >
            <div
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '8px',
                borderBottom: '1px solid #f1f5f9',
                paddingBottom: '8px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <span
                  style={{
                    width: '28px',
                    height: '28px',
                    borderRadius: '50%',
                    backgroundColor: '#e0e7ff',
                    color: '#3730a3',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '0.75rem',
                    fontWeight: 700,
                  }}
                  aria-hidden="true"
                >
                  {author ? author.name.charAt(0).toUpperCase() : '#'}
                </span>
                <span style={{ fontSize: '0.875rem', fontWeight: 600, color: '#1e293b' }}>
                  {authorLabel}
                </span>
                {author?.email && (
                  <span style={{ fontSize: '0.75rem', color: '#64748b' }}>
                    &lt;{author.email}&gt;
                  </span>
                )}
              </div>

              <time
                dateTime={comment.created_at}
                style={{ fontSize: '0.75rem', color: '#475569', fontWeight: 500 }}
              >
                {formatCommentDate(comment.created_at)}
              </time>
            </div>

            <p
              style={{
                margin: 0,
                fontSize: '0.875rem',
                color: '#334155',
                lineHeight: 1.6,
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {comment.message}
            </p>
          </article>
        );
      })}
    </div>
  );
};
