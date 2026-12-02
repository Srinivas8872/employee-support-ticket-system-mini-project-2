import { useEffect, useState, type FC } from 'react';
import { TicketListPage } from './pages/TicketListPage.tsx';
import { TicketDetailPage } from './pages/TicketDetailPage.tsx';
import { KnowledgeBaseSearchPage } from './pages/KnowledgeBaseSearchPage.tsx';
import { AuthPage } from './pages/AuthPage.tsx';
import { restoreSession, logout } from './services/authService.ts';
import type { User } from './types/user.ts';
import type { AppView } from './types/knowledgeBase.ts';
import { Spinner } from './components/common/Spinner.tsx';

export const App: FC = () => {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [isInitializing, setIsInitializing] = useState<boolean>(true);

  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(() => {
    const params = new URLSearchParams(window.location.search);
    const id = params.get('ticketId');
    return id ? Number(id) : null;
  });

  const [activeView, setActiveView] = useState<AppView>(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get('view') === 'knowledge-base' ? 'knowledge-base' : 'tickets';
  });

  // Restore session on app load
  useEffect(() => {
    let isCancelled = false;
    const initAuth = async () => {
      try {
        const user = await restoreSession();
        if (!isCancelled) {
          setCurrentUser(user);
        }
      } catch {
        if (!isCancelled) {
          setCurrentUser(null);
        }
      } finally {
        if (!isCancelled) {
          setIsInitializing(false);
        }
      }
    };

    initAuth();

    const handleUnauthorized = () => {
      setCurrentUser(null);
    };

    const handleLogoutEvent = () => {
      setCurrentUser(null);
    };

    window.addEventListener('auth:unauthorized', handleUnauthorized);
    window.addEventListener('auth:logout', handleLogoutEvent);

    return () => {
      isCancelled = true;
      window.removeEventListener('auth:unauthorized', handleUnauthorized);
      window.removeEventListener('auth:logout', handleLogoutEvent);
    };
  }, []);

  const handleLogout = () => {
    logout();
    setCurrentUser(null);
  };

  const handleSelectTicket = (id: number) => {
    setActiveView('tickets');
    setSelectedTicketId(id);
    const url = new URL(window.location.href);
    url.searchParams.delete('view');
    url.searchParams.set('ticketId', String(id));
    window.history.pushState({}, '', url.toString());
  };

  const handleBack = () => {
    setSelectedTicketId(null);
    const url = new URL(window.location.href);
    url.searchParams.delete('ticketId');
    window.history.pushState({}, '', url.toString());
  };

  const handleNavigate = (view: AppView) => {
    setActiveView(view);
    setSelectedTicketId(null);
    const url = new URL(window.location.href);
    url.searchParams.delete('ticketId');
    if (view === 'knowledge-base') {
      url.searchParams.set('view', 'knowledge-base');
    } else {
      url.searchParams.delete('view');
    }
    window.history.pushState({}, '', url.toString());
  };

  useEffect(() => {
    const handlePopState = () => {
      const params = new URLSearchParams(window.location.search);
      const id = params.get('ticketId');
      setSelectedTicketId(id ? Number(id) : null);
      setActiveView(params.get('view') === 'knowledge-base' ? 'knowledge-base' : 'tickets');
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  if (isInitializing) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          backgroundColor: '#f8fafc',
          gap: '12px',
        }}
      >
        <Spinner size="large" label="Loading session..." />
      </div>
    );
  }

  if (!currentUser) {
    return <AuthPage onLoginSuccess={(user) => setCurrentUser(user)} />;
  }

  if (selectedTicketId !== null) {
    return (
      <TicketDetailPage
        ticketId={selectedTicketId}
        onBack={handleBack}
        currentUser={currentUser}
        onLogout={handleLogout}
        onNavigate={handleNavigate}
      />
    );
  }

  if (activeView === 'knowledge-base') {
    return (
      <KnowledgeBaseSearchPage
        currentUser={currentUser}
        onLogout={handleLogout}
        onNavigate={handleNavigate}
      />
    );
  }

  return (
    <TicketListPage
      onSelectTicket={handleSelectTicket}
      currentUser={currentUser}
      onLogout={handleLogout}
      onNavigate={handleNavigate}
    />
  );
};

export default App;
