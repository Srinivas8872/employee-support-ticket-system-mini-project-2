import { useState, type FC, type FormEvent } from 'react';
import { createUser } from '../../services/userService.ts';
import { ApiError } from '../../services/api.ts';
import type { User, UserRole } from '../../types/user.ts';
import { Modal } from './Modal.tsx';
import { Button } from './Button.tsx';
import { Alert } from './Alert.tsx';

interface RegisterUserModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUserRegistered: (user: User) => void;
}

interface FormErrors {
  name?: string;
  email?: string;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const RegisterUserModal: FC<RegisterUserModalProps> = ({
  isOpen,
  onClose,
  onUserRegistered,
}) => {
  const [name, setName] = useState<string>('');
  const [email, setEmail] = useState<string>('');
  const [role, setRole] = useState<UserRole>('employee');

  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errors, setErrors] = useState<FormErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);

  const resetForm = () => {
    setName('');
    setEmail('');
    setRole('employee');
    setErrors({});
    setApiError(null);
  };

  const handleClose = () => {
    resetForm();
    onClose();
  };

  const validate = (): boolean => {
    const newErrors: FormErrors = {};

    if (!name.trim()) {
      newErrors.name = 'Full name is required and cannot be whitespace only.';
    } else if (name.trim().length > 100) {
      newErrors.name = 'Name cannot exceed 100 characters.';
    }

    if (!email.trim()) {
      newErrors.email = 'Email address is required.';
    } else if (!EMAIL_REGEX.test(email.trim())) {
      newErrors.email = 'Please enter a valid email address (e.g., employee@company.com).';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setApiError(null);

    if (!validate()) {
      return;
    }

    setIsSubmitting(true);

    try {
      const newUser = await createUser({
        name: name.trim(),
        email: email.trim().toLowerCase(),
        role,
      });

      resetForm();
      onUserRegistered(newUser);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setApiError(err.message);
      } else if (err instanceof Error) {
        setApiError(err.message);
      } else {
        setApiError('An unexpected error occurred while registering the user.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={handleClose} title="Register New Employee">
      <form
        onSubmit={handleSubmit}
        noValidate
        style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}
        aria-label="Register new employee form"
      >
        {apiError && (
          <Alert
            type="error"
            title="Registration Failed"
            message={apiError}
          />
        )}

        {/* Name input */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <label
            htmlFor="register-name"
            style={{ fontSize: '0.875rem', fontWeight: 600, color: '#1e293b' }}
          >
            Full Name <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
          </label>
          <input
            id="register-name"
            type="text"
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              if (errors.name) setErrors((prev) => ({ ...prev, name: undefined }));
            }}
            disabled={isSubmitting}
            maxLength={100}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.name)}
            aria-describedby={errors.name ? 'register-name-error' : undefined}
            placeholder="e.g. Jane Smith"
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: errors.name ? '1px solid #dc2626' : '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
            }}
          />
          {errors.name && (
            <span
              id="register-name-error"
              role="alert"
              style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
            >
              {errors.name}
            </span>
          )}
        </div>

        {/* Email input */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <label
            htmlFor="register-email"
            style={{ fontSize: '0.875rem', fontWeight: 600, color: '#1e293b' }}
          >
            Email Address <span style={{ color: '#dc2626' }} aria-hidden="true">*</span>
          </label>
          <input
            id="register-email"
            type="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (errors.email) setErrors((prev) => ({ ...prev, email: undefined }));
            }}
            disabled={isSubmitting}
            required
            aria-required="true"
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? 'register-email-error' : undefined}
            placeholder="e.g. jane.smith@company.com"
            style={{
              padding: '9px 12px',
              fontSize: '0.875rem',
              borderRadius: '6px',
              border: errors.email ? '1px solid #dc2626' : '1px solid #cbd5e1',
              outline: 'none',
              backgroundColor: '#ffffff',
              color: '#0f172a',
            }}
          />
          {errors.email && (
            <span
              id="register-email-error"
              role="alert"
              style={{ fontSize: '0.75rem', color: '#dc2626', fontWeight: 500 }}
            >
              {errors.email}
            </span>
          )}
        </div>

        {/* Role input */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <label
            htmlFor="register-role"
            style={{ fontSize: '0.875rem', fontWeight: 600, color: '#1e293b' }}
          >
            Role
          </label>
          <select
            id="register-role"
            value={role}
            onChange={(e) => setRole(e.target.value as UserRole)}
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
            <option value="employee">Employee</option>
            <option value="support_staff">Support Staff</option>
          </select>
        </div>

        {/* Actions */}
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
            onClick={handleClose}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            isLoading={isSubmitting}
            disabled={isSubmitting}
          >
            Register Employee
          </Button>
        </div>
      </form>
    </Modal>
  );
};
