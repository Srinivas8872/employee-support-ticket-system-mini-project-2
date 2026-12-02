import { useState, type FC, type FormEvent } from 'react';
import { register, login } from '../../services/authService.ts';
import { ApiError } from '../../services/api.ts';
import type { User } from '../../types/user.ts';
import { Button } from '../common/Button.tsx';
import { Alert } from '../common/Alert.tsx';

interface RegisterFormProps {
  onSuccess: (user: User) => void;
  onSwitchToLogin: () => void;
}

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const RegisterForm: FC<RegisterFormProps> = ({ onSuccess, onSwitchToLogin }) => {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    const trimmedName = name.trim();
    const trimmedEmail = email.trim().toLowerCase();

    if (!trimmedName) {
      setErrorMessage('Full name is required.');
      return;
    }
    if (!trimmedEmail || !EMAIL_REGEX.test(trimmedEmail)) {
      setErrorMessage('Please provide a valid work email address.');
      return;
    }
    if (password.length < 8) {
      setErrorMessage('Password must be at least 8 characters long.');
      return;
    }
    if (password !== confirmPassword) {
      setErrorMessage('Passwords do not match.');
      return;
    }

    setIsLoading(true);
    try {
      // Step 1: Register user with backend
      await register({
        name: trimmedName,
        email: trimmedEmail,
        password,
      });

      // Step 2: Automatically sign the user in with new credentials
      try {
        const { user } = await login({ email: trimmedEmail, password });
        onSuccess(user);
      } catch {
        // In the rare event auto-login fails, switch to login page
        onSwitchToLogin();
      }
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage('Registration failed. Please try again.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {errorMessage && (
        <Alert type="error" message={errorMessage} />
      )}

      <div>
        <label
          htmlFor="register-name-input"
          style={{
            display: 'block',
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
            marginBottom: '6px',
          }}
        >
          Full Name
        </label>
        <input
          id="register-name-input"
          type="text"
          autoComplete="name"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="e.g. Alice Montgomery"
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '10px 12px',
            fontSize: '0.9375rem',
            border: '1px solid #cbd5e1',
            borderRadius: '6px',
            outline: 'none',
            backgroundColor: isLoading ? '#f8fafc' : '#ffffff',
            boxSizing: 'border-box',
          }}
        />
      </div>

      <div>
        <label
          htmlFor="register-email-input"
          style={{
            display: 'block',
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
            marginBottom: '6px',
          }}
        >
          Work Email
        </label>
        <input
          id="register-email-input"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="name@company.com"
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '10px 12px',
            fontSize: '0.9375rem',
            border: '1px solid #cbd5e1',
            borderRadius: '6px',
            outline: 'none',
            backgroundColor: isLoading ? '#f8fafc' : '#ffffff',
            boxSizing: 'border-box',
          }}
        />
      </div>

      <div>
        <label
          htmlFor="register-password-input"
          style={{
            display: 'block',
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
            marginBottom: '6px',
          }}
        >
          Password (min. 8 characters)
        </label>
        <input
          id="register-password-input"
          type="password"
          autoComplete="new-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="••••••••"
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '10px 12px',
            fontSize: '0.9375rem',
            border: '1px solid #cbd5e1',
            borderRadius: '6px',
            outline: 'none',
            backgroundColor: isLoading ? '#f8fafc' : '#ffffff',
            boxSizing: 'border-box',
          }}
        />
      </div>

      <div>
        <label
          htmlFor="register-confirm-password-input"
          style={{
            display: 'block',
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
            marginBottom: '6px',
          }}
        >
          Confirm Password
        </label>
        <input
          id="register-confirm-password-input"
          type="password"
          autoComplete="new-password"
          required
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          placeholder="••••••••"
          disabled={isLoading}
          style={{
            width: '100%',
            padding: '10px 12px',
            fontSize: '0.9375rem',
            border: '1px solid #cbd5e1',
            borderRadius: '6px',
            outline: 'none',
            backgroundColor: isLoading ? '#f8fafc' : '#ffffff',
            boxSizing: 'border-box',
          }}
        />
      </div>

      <Button
        id="register-submit-button"
        type="submit"
        variant="primary"
        disabled={isLoading}
        style={{
          width: '100%',
          marginTop: '8px',
          padding: '10px 16px',
          fontWeight: 600,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '8px',
        }}
      >
        {isLoading && (
          <span
            style={{
              width: '14px',
              height: '14px',
              border: '2px solid #ffffff',
              borderTopColor: 'transparent',
              borderRadius: '50%',
              display: 'inline-block',
              animation: 'spin 0.8s linear infinite',
            }}
          />
        )}
        <span>{isLoading ? 'Creating Account...' : 'Create Account'}</span>
      </Button>

      <div
        style={{
          marginTop: '8px',
          textAlign: 'center',
          fontSize: '0.875rem',
          color: '#64748b',
        }}
      >
        Already have an account?{' '}
        <button
          id="switch-to-login-button"
          type="button"
          onClick={onSwitchToLogin}
          disabled={isLoading}
          style={{
            background: 'none',
            border: 'none',
            color: '#2563eb',
            fontWeight: 600,
            cursor: 'pointer',
            padding: 0,
            textDecoration: 'underline',
          }}
        >
          Sign in
        </button>
      </div>
    </form>
  );
};
