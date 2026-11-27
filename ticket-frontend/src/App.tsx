import { useEffect, useState, type FC } from 'react';
import { TicketListPage } from './pages/TicketListPage.tsx';
import { TicketDetailPage } from './pages/TicketDetailPage.tsx';

export const App: FC = () => {
  const [selectedTicketId, setSelectedTicketId] = useState<number | null>(() => {
    const params = new URLSearchParams(window.location.search);
    const id = params.get('ticketId');
    return id ? Number(id) : null;
  });

  const handleSelectTicket = (id: number) => {
    setSelectedTicketId(id);
    const url = new URL(window.location.href);
    url.searchParams.set('ticketId', String(id));
    window.history.pushState({}, '', url.toString());
  };

  const handleBack = () => {
    setSelectedTicketId(null);
    const url = new URL(window.location.href);
    url.searchParams.delete('ticketId');
    window.history.pushState({}, '', url.toString());
  };

  useEffect(() => {
    const handlePopState = () => {
      const params = new URLSearchParams(window.location.search);
      const id = params.get('ticketId');
      setSelectedTicketId(id ? Number(id) : null);
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  if (selectedTicketId !== null) {
    return (
      <TicketDetailPage
        ticketId={selectedTicketId}
        onBack={handleBack}
      />
    );
  }

  return (
    <TicketListPage
      onSelectTicket={handleSelectTicket}
    />
  );
};

export default App;
