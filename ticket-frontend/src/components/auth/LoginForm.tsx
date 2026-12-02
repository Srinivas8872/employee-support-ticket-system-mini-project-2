import { useState, type FC, type FormEvent } from 'react';
import { login } from '../../services/authService.ts';
import { ApiError } from '../../services/api.ts';
import type { User } from '../../types/user.ts';
import { Button } from '../common/Button.tsx';
import { Alert } from '../common/Alert.tsx';

interface LoginFormProps {
  onSuccess: (user: User) => void;
  onSwitchToRegister: () => void;
}

export const LoginForm: FC<LoginFormProps> = ({ onSuccess, onSwitchToRegister }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setErrorMessage('Please provide both email and password.');
      return;
    }

    setIsLoading(true);
    try {
      const { user } = await login({ email: trimmedEmail, password });
      onSuccess(user);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setErrorMessage(err.message);
      } else if (err instanceof Error) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage('Failed to sign in. Please verify your credentials.');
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
          htmlFor="login-email-input"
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
          id="login-email-input"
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
          htmlFor="login-password-input"
          style={{
            display: 'block',
            fontSize: '0.875rem',
            fontWeight: 600,
            color: '#1e293b',
            marginBottom: '6px',
          }}
        >
          Password
        </label>
        <input
          id="login-password-input"
          type="password"
          autoComplete="current-password"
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

      <Button
        id="login-submit-button"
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
        <span>{isLoading ? 'Signing In...' : 'Sign In'}</span>
      </Button>

      <div
        style={{
          marginTop: '8px',
          textAlign: 'center',
          fontSize: '0.875rem',
          color: '#64748b',
        }}
      >
        Don't have an account?{' '}
        <button
          id="switch-to-register-button"
          type="button"
          onClick={onSwitchToRegister}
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
          Register here
        </button>
      </div>
    </form>
  );
};
