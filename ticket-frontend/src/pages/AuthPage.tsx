import { useState, type FC } from 'react';
import type { User } from '../types/user.ts';
import { LoginForm } from '../components/auth/LoginForm.tsx';
import { RegisterForm } from '../components/auth/RegisterForm.tsx';

interface AuthPageProps {
  onLoginSuccess: (user: User) => void;
}

export const AuthPage: FC<AuthPageProps> = ({ onLoginSuccess }) => {
  const [isRegister, setIsRegister] = useState(false);

  return (
    <div
      style={{
        minHeight: '100vh',
        backgroundColor: '#f8fafc',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: 'center',
        padding: '24px 16px',
        boxSizing: 'border-box',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '440px',
        }}
      >
        {/* Branding */}
        <div
          style={{
            textAlign: 'center',
            marginBottom: '28px',
          }}
        >
          <div
            style={{
              width: '48px',
              height: '48px',
              borderRadius: '12px',
              backgroundColor: '#2563eb',
              color: '#ffffff',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 800,
              fontSize: '1.5rem',
              marginBottom: '12px',
              boxShadow: '0 4px 6px -1px rgba(37, 99, 235, 0.2)',
            }}
            aria-hidden="true"
          >
            SP
          </div>
          <h1
            style={{
              margin: '0 0 6px 0',
              fontSize: '1.625rem',
              fontWeight: 700,
              color: '#0f172a',
              letterSpacing: '-0.025em',
            }}
          >
            SupportPortal
          </h1>
          <p
            style={{
              margin: 0,
              fontSize: '0.875rem',
              color: '#64748b',
            }}
          >
            Employee IT & Facility Support Management
          </p>
        </div>

        {/* Card */}
        <div
          style={{
            backgroundColor: '#ffffff',
            borderRadius: '12px',
            border: '1px solid #e2e8f0',
            boxShadow: '0 4px 12px 0 rgba(0, 0, 0, 0.05)',
            padding: '32px 28px',
          }}
        >
          <div style={{ marginBottom: '20px' }}>
            <h2
              style={{
                margin: '0 0 4px 0',
                fontSize: '1.25rem',
                fontWeight: 700,
                color: '#0f172a',
              }}
            >
              {isRegister ? 'Create an Employee Account' : 'Sign In to Your Account'}
            </h2>
            <p
              style={{
                margin: 0,
                fontSize: '0.875rem',
                color: '#64748b',
              }}
            >
              {isRegister
                ? 'Enter your work details to access tickets and submit support requests.'
                : 'Enter your credentials to manage tickets and view SLA progress.'}
            </p>
          </div>

          {isRegister ? (
            <RegisterForm
              onSuccess={onLoginSuccess}
              onSwitchToLogin={() => setIsRegister(false)}
            />
          ) : (
            <LoginForm
              onSuccess={onLoginSuccess}
              onSwitchToRegister={() => setIsRegister(true)}
            />
          )}
        </div>
      </div>
    </div>
  );
};
