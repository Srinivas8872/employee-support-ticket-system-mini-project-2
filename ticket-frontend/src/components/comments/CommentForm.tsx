import { useState, type FC, type FormEvent } from 'react';
import { addComment } from '../../services/commentService.ts';
import { ApiError } from '../../services/api.ts';
import type { Comment } from '../../types/comment.ts';
import type { User } from '../../types/user.ts';
import { Button } from '../common/Button.tsx';
import { Alert } from '../common/Alert.tsx';

interface CommentFormProps {
  ticketId: number;
  users: User[];
  onCommentAdded: (comment: Comment) => void;
}

interface FormErrors {
  message?: string;
  userId?: string;
}

export const CommentForm: FC<CommentFormProps> = ({
  ticketId,
  users,
  onCommentAdded,
}) => {
  const [message, setMessage] = useState<string>('');
  const [selectedUserId, setSelectedUserId] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errors, setErrors] = useState<FormErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const validate = (): boolean => {
    const newErrors: FormErrors = {};

    if (!message.trim()) {
      newErrors.message = 'Comment message cannot be empty or whitespace only.';
    }

    if (!selectedUserId || Number(selectedUserId) <= 0) {
      newErrors.userId = 'Please select the employee authoring this comment.';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setApiError(null);
    setSuccessMessage(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);

    try {
      const newComment = await addComment(ticketId, {
        message: message.trim(),
        user_id: Number(selectedUserId),
      });

      setMessage('');
      setErrors({});
      setSuccessMessage('Comment posted successfully.');
      onCommentAdded(newComment);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setApiError(err.message);
      } else if (err instanceof Error) {
        setApiError(err.message);
      } else {
        setApiError('Failed to post comment. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '14px',
        backgroundColor: '#ffffff',
        border: '1px solid #e2e8f0',
        borderRadius: '8px',
        padding: '20px',
      }}
      aria-label="Add new comment to ticket"
    >
      <h3
        style={{
          margin: 0,
          fontSize: '1rem',
          fontWeight: 600,
          color: '#1e293b',
        }}
      >
        Add a Comment
      </h3>

      {apiError && (
        <Alert
          type="error"
          title="Could not add comment"
          message={apiError}
        />
      )}

      {successMessage && (
        <span
          role="status"
          aria-live="polite"
          style={{
            fontSize: '0.8125rem',
            color: '#166534',
            backgroundColor: '#f0fdf4',
            border: '1px solid #bbf7d0',
            padding: '6px 12px',
            borderRadius: '6px',
            fontWeight: 500,
          }}
        >
          ✓ {successMessage}
        </span>
      )}

      {/* Author / User selection */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <label
          htmlFor={`comment-author-${ticketId}`}
          style={{
            fontSize: '0.8125rem',
            fontWeight: 600,
            color: '#334155',
          }}
        >
          Comment As (Author) <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
        </label>
        <select
          id={`comment-author-${ticketId}`}
          value={selectedUserId}
          onChange={(e) => {
            setSelectedUserId(e.target.value);
            if (errors.userId) setErrors((prev) => ({ ...prev, userId: undefined }));
          }}
          disabled={isSubmitting}
          required
          aria-required="true"
          aria-invalid={Boolean(errors.userId)}
          aria-describedby={errors.userId ? 'comment-author-error' : undefined}
          style={{
            padding: '8px 12px',
            fontSize: '0.875rem',
            borderRadius: '6px',
            border: errors.userId ? '1px solid #dc2626' : '1px solid #cbd5e1',
            outline: 'none',
            backgroundColor: '#ffffff',
            color: '#0f172a',
            cursor: 'pointer',
          }}
        >
          <option value="">-- Select authoring employee --</option>
          {users.map((user) => (
            <option key={user.id} value={user.id}>
              {user.name} ({user.email}) - {user.role}
            </option>
          ))}
        </select>
        {errors.userId && (
          <span
            id="comment-author-error"
            role="alert"
            style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
          >
            {errors.userId}
          </span>
        )}
      </div>

      {/* Comment Message */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <label
          htmlFor={`comment-message-${ticketId}`}
          style={{
            fontSize: '0.8125rem',
            fontWeight: 600,
            color: '#334155',
          }}
        >
          Message <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
        </label>
        <textarea
          id={`comment-message-${ticketId}`}
          rows={3}
          value={message}
          onChange={(e) => {
            setMessage(e.target.value);
            if (errors.message) setErrors((prev) => ({ ...prev, message: undefined }));
          }}
          disabled={isSubmitting}
          required
          aria-required="true"
          aria-invalid={Boolean(errors.message)}
          aria-describedby={errors.message ? 'comment-message-error' : undefined}
          placeholder="Write your update or reply here..."
          style={{
            padding: '9px 12px',
            fontSize: '0.875rem',
            borderRadius: '6px',
            border: errors.message ? '1px solid #dc2626' : '1px solid #cbd5e1',
            outline: 'none',
            backgroundColor: '#ffffff',
            color: '#0f172a',
            fontFamily: 'inherit',
            resize: 'vertical',
          }}
        />
        {errors.message && (
          <span
            id="comment-message-error"
            role="alert"
            style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
          >
            {errors.message}
          </span>
        )}
      </div>

      {/* Submit Button */}
      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
        <Button
          type="submit"
          variant="primary"
          isLoading={isSubmitting}
          disabled={isSubmitting || users.length === 0}
        >
          Post Comment
        </Button>
      </div>
    </form>
  );
};
