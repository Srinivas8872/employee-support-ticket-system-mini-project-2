import {
  useEffect,
  useState,
  type FC,
  type FormEvent,
} from 'react';
import { createTicket } from '../../services/ticketService.ts';
import { getUsers } from '../../services/userService.ts';
import { ApiError } from '../../services/api.ts';
import type { Ticket, TicketCreatePayload, TicketPriority } from '../../types/ticket.ts';
import type { User } from '../../types/user.ts';
import { Button } from '../common/Button.tsx';
import { Alert } from '../common/Alert.tsx';
import { Spinner } from '../common/Spinner.tsx';
import { RegisterUserModal } from '../common/RegisterUserModal.tsx';

interface CreateTicketFormProps {
  onSuccess: (createdTicket: Ticket) => void;
  onCancel: () => void;
}

interface FormErrors {
  title?: string;
  category?: string;
  userId?: string;
}

export const CreateTicketForm: FC<CreateTicketFormProps> = ({
  onSuccess,
  onCancel,
}) => {
  // Form input states
  const [title, setTitle] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [category, setCategory] = useState<string>('');
  const [priority, setPriority] = useState<TicketPriority>('low');
  const [selectedUserId, setSelectedUserId] = useState<string>('');

  // Form lifecycle states
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [formErrors, setFormErrors] = useState<FormErrors>({});
  const [submitError, setSubmitError] = useState<string | null>(null);

  // User list states
  const [users, setUsers] = useState<User[]>([]);
  const [isLoadingUsers, setIsLoadingUsers] = useState<boolean>(true);
  const [userError, setUserError] = useState<string | null>(null);
  const [userRetryCount, setUserRetryCount] = useState<number>(0);
  const [isRegisterUserModalOpen, setIsRegisterUserModalOpen] = useState<boolean>(false);
  const [userRegisteredNotice, setUserRegisteredNotice] = useState<string | null>(null);

  // Load real existing users from backend
  useEffect(() => {
    let isCancelled = false;

    const fetchUsers = async () => {
      try {
        const data = await getUsers();
        if (!isCancelled) {
          setUsers(data);
          setUserError(null);
        }
      } catch (err: unknown) {
        if (!isCancelled) {
          if (err instanceof ApiError) {
            setUserError(err.message);
          } else if (err instanceof Error) {
            setUserError(err.message);
          } else {
            setUserError('Failed to load user list.');
          }
        }
      } finally {
        if (!isCancelled) {
          setIsLoadingUsers(false);
        }
      }
    };

    fetchUsers();

    return () => {
      isCancelled = true;
    };
  }, [userRetryCount]);

  const handleRetryUsers = () => {
    setIsLoadingUsers(true);
    setUserError(null);
    setUserRetryCount((count) => count + 1);
  };

  const handleUserRegistered = (newUser: User) => {
    setUsers((prev) => [...prev, newUser]);
    setSelectedUserId(String(newUser.id));
    setFormErrors((prev) => ({ ...prev, userId: undefined }));
    setIsRegisterUserModalOpen(false);
    setUserRegisteredNotice(`Registered and selected: ${newUser.name} (${newUser.email})`);
  };

  // Client-side field validation
  const validate = (): boolean => {
    const errors: FormErrors = {};

    if (!title.trim()) {
      errors.title = 'Title is required and cannot be empty or whitespace only.';
    } else if (title.trim().length > 200) {
      errors.title = 'Title cannot exceed 200 characters.';
    }

    if (!category.trim()) {
      errors.category = 'Category is required and cannot be empty or whitespace only.';
    } else if (category.trim().length > 100) {
      errors.category = 'Category cannot exceed 100 characters.';
    }

    if (!selectedUserId || Number(selectedUserId) <= 0) {
      errors.userId = 'Please select a valid employee for this ticket.';
    }

    setFormErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setSubmitError(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);

    const payload: TicketCreatePayload = {
      title: title.trim(),
      category: category.trim(),
      user_id: Number(selectedUserId),
      description: description.trim() ? description.trim() : null,
      priority,
    };

    try {
      const createdTicket = await createTicket(payload);
      onSuccess(createdTicket);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setSubmitError(err.message);
      } else if (err instanceof Error) {
        setSubmitError(err.message);
      } else {
        setSubmitError('Failed to create ticket. Please verify inputs and try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <>
      <form
        onSubmit={handleSubmit}
        noValidate
        style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}
        aria-label="Create support ticket form"
      >
      {/* Form Submission Error Alert */}
      {submitError && (
        <Alert
          type="error"
          title="Submission Failed"
          message={submitError}
        />
      )}

      {/* Ticket Title */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <label
          htmlFor="ticket-title-input"
          style={{
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
          }}
        >
          Title <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
        </label>
        <input
          id="ticket-title-input"
          type="text"
          value={title}
          onChange={(e) => {
            setTitle(e.target.value);
            if (formErrors.title) {
              setFormErrors((prev) => ({ ...prev, title: undefined }));
            }
          }}
          disabled={isSubmitting}
          maxLength={200}
          required
          aria-required="true"
          aria-invalid={Boolean(formErrors.title)}
          aria-describedby={formErrors.title ? 'title-error' : undefined}
          placeholder="Brief summary of the issue (e.g. Cannot connect to VPN)"
          style={{
            padding: '9px 12px',
            fontSize: '0.875rem',
            borderRadius: '6px',
            border: formErrors.title ? '1px solid #dc2626' : '1px solid #cbd5e1',
            outline: 'none',
            backgroundColor: '#ffffff',
            color: '#0f172a',
          }}
        />
        {formErrors.title && (
          <span
            id="title-error"
            role="alert"
            style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
          >
            {formErrors.title}
          </span>
        )}
      </div>

      {/* Employee / User Selector */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '4px' }}>
          <label
            htmlFor="ticket-user-select"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#1e293b',
            }}
          >
            Employee / Requester <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
          </label>
          <button
            type="button"
            onClick={() => {
              setUserRegisteredNotice(null);
              setIsRegisterUserModalOpen(true);
            }}
            disabled={isSubmitting}
            style={{
              background: 'none',
              border: 'none',
              color: '#2563eb',
              fontSize: '0.8125rem',
              fontWeight: 600,
              cursor: 'pointer',
              padding: '2px 4px',
              textDecoration: 'underline',
            }}
          >
            + Register New Employee
          </button>
        </div>

        {userRegisteredNotice && (
          <span
            style={{
              fontSize: '0.75rem',
              color: '#166534',
              backgroundColor: '#f0fdf4',
              border: '1px solid #bbf7d0',
              padding: '4px 8px',
              borderRadius: '4px',
            }}
          >
            ✓ {userRegisteredNotice}
          </span>
        )}

        {isLoadingUsers ? (
          <div style={{ padding: '8px 0' }}>
            <Spinner label="Loading employees from API..." size="small" />
          </div>
        ) : userError ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
            <span style={{ fontSize: '0.8125rem', color: '#dc2626' }}>
              Error loading employees: {userError}
            </span>
            <Button
              type="button"
              variant="outline"
              onClick={handleRetryUsers}
              style={{ alignSelf: 'flex-start', padding: '4px 10px', fontSize: '0.75rem' }}
            >
              Retry Loading Employees
            </Button>
          </div>
        ) : users.length === 0 ? (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              padding: '8px 12px',
              backgroundColor: '#f8fafc',
              border: '1px dashed #cbd5e1',
              borderRadius: '6px',
            }}
          >
            <span style={{ fontSize: '0.8125rem', color: '#64748b' }}>
              No registered employees found.
            </span>
            <Button
              type="button"
              variant="outline"
              onClick={() => setIsRegisterUserModalOpen(true)}
              style={{ padding: '4px 10px', fontSize: '0.75rem' }}
            >
              Register Employee Now
            </Button>
          </div>
        ) : (
          <select
            id="ticket-user-select"
            value={selectedUserId}
            onChange={(e) => {
              setSelectedUserId(e.target.value);
              if (formErrors.userId) {
                setFormErrors((prev) => ({ ...prev, userId: undefined }));
              }
            }}
            disabled={isSubmitting}
            required
            aria-required="true"
            aria-invalid={Boolean(formErrors.userId)}
            aria-describedby={formErrors.userId ? 'user-error' : undefined}
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: formErrors.userId ? '1px solid #dc2626' : '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
              cursor: 'pointer',
            }}
          >
            <option value="">-- Select an employee --</option>
            {users.map((user) => (
              <option key={user.id} value={user.id}>
                {user.name} ({user.email}) - {user.role}
              </option>
            ))}
          </select>
        )}

        {formErrors.userId && (
          <span
            id="user-error"
            role="alert"
            style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
          >
            {formErrors.userId}
          </span>
        )}
      </div>

      {/* Category and Priority Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '16px',
        }}
      >
        {/* Category */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <label
            htmlFor="ticket-category-input"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#1e293b',
            }}
          >
            Category <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
          </label>
          <input
            id="ticket-category-input"
            type="text"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              if (formErrors.category) {
                setFormErrors((prev) => ({ ...prev, category: undefined }));
              }
            }}
            disabled={isSubmitting}
            maxLength={100}
            required
            aria-required="true"
            aria-invalid={Boolean(formErrors.category)}
            aria-describedby={formErrors.category ? 'category-error' : undefined}
            placeholder="e.g. Hardware, Network, Software"
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: formErrors.category ? '1px solid #dc2626' : '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
            }}
          />
          {formErrors.category && (
            <span
              id="category-error"
              role="alert"
              style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
            >
              {formErrors.category}
            </span>
          )}
        </div>

        {/* Priority */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <label
            htmlFor="ticket-priority-select"
            style={{
              fontSize: '0.875rem',
              fontWeight: 600,
              color: '#1e293b',
            }}
          >
            Priority
          </label>
          <select
            id="ticket-priority-select"
            value={priority}
            onChange={(e) => setPriority(e.target.value as TicketPriority)}
            disabled={isSubmitting}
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
            <option value="low">Low (Standard)</option>
            <option value="medium">Medium (Elevated)</option>
            <option value="high">High (Urgent)</option>
          </select>
        </div>
      </div>

      {/* Description */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        <label
          htmlFor="ticket-description-input"
          style={{
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
          }}
        >
          Description <span style={{ fontSize: '0.75rem', color: '#64748b' }}>(Optional)</span>
        </label>
        <textarea
          id="ticket-description-input"
          rows={4}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          disabled={isSubmitting}
          placeholder="Include any specific details, error messages, or context..."
          style={{
            padding: '9px 12px',
            fontSize: '0.875rem',
            borderRadius: '6px',
            border: '1px solid #cbd5e1',
            outline: 'none',
            backgroundColor: '#ffffff',
            color: '#0f172a',
            fontFamily: 'inherit',
            resize: 'vertical',
          }}
        />
      </div>

      {/* Form Action Buttons */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'flex-end',
          gap: '12px',
          paddingTop: '12px',
          borderTop: '1px solid #f1f5f9',
        }}
      >
        <Button
          type="button"
          variant="secondary"
          onClick={onCancel}
          disabled={isSubmitting}
        >
          Cancel
        </Button>
        <Button
          type="submit"
          variant="primary"
          isLoading={isSubmitting}
          disabled={isSubmitting || isLoadingUsers || users.length === 0}
        >
          Create Ticket
        </Button>
      </div>
    </form>

    <RegisterUserModal
      isOpen={isRegisterUserModalOpen}
      onClose={() => setIsRegisterUserModalOpen(false)}
      onUserRegistered={handleUserRegistered}
    />
  </>
  );
};
