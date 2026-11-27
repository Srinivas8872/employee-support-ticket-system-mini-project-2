import type { FC, ReactNode } from 'react';

interface PageContainerProps {
  children: ReactNode;
  className?: string;
}

export const PageContainer: FC<PageContainerProps> = ({ children, className = '' }) => {
  return (
    <main
      className={`page-container ${className}`}
      style={{
        maxWidth: '1200px',
        width: '100%',
        margin: '0 auto',
        padding: '28px 24px 64px 24px',
        boxSizing: 'border-box',
        minHeight: 'calc(100vh - 70px)',
        textAlign: 'left',
      }}
    >
      {children}
    </main>
  );
};
