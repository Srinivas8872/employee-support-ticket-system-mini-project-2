import type { FC } from 'react';
import { formatSimilarityPercent } from '../../services/knowledgeBaseService.ts';
import type { SimilarTicketMatch } from '../../types/knowledgeBase.ts';
import type { TicketPriority } from '../../types/ticket.ts';
import { Badge, type BadgeVariant } from '../common/Badge.tsx';

interface SimilarTicketCardProps {
  match: SimilarTicketMatch;
}

const KNOWN_PRIORITIES: ReadonlySet<string> = new Set(['low', 'medium', 'high']);

export const SimilarTicketCard: FC<SimilarTicketCardProps> = ({ match }) => {
  const normalizedPriority = String(match.priority || '').trim().toLowerCase();
  const priorityVariant: BadgeVariant = KNOWN_PRIORITIES.has(normalizedPriority)
    ? (normalizedPriority as TicketPriority)
    : 'default';
  const similarityLabel = formatSimilarityPercent(match.similarity_score);

  return (
    <li style={{ listStyle: 'none' }}>
      <article
        aria-labelledby={`kb-match-title-${match.ticket_id}`}
        className="ticket-card"
        style={{
          backgroundColor: '#ffffff',
          border: '1px solid #e2e8f0',
          borderRadius: '10px',
          padding: '20px',
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: '14px',
          height: '100%',
          boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.05)',
        }}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '8px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <span
                className="kb-ticket-id"
                style={{
                  fontSize: '0.8125rem',
                  fontWeight: 700,
                  color: '#1e293b',
                  backgroundColor: '#f1f5f9',
                  padding: '2px 8px',
                  borderRadius: '4px',
                }}
              >
                #{match.ticket_id}
              </span>
              <Badge variant="category">{match.category}</Badge>
              <Badge variant={priorityVariant}>
                {normalizedPriority ? normalizedPriority.toUpperCase() : 'UNKNOWN'}
              </Badge>
            </div>

            <span
              className="kb-similarity-score"
              style={{
                fontSize: '0.8125rem',
                fontWeight: 700,
                color: '#1e40af',
                backgroundColor: '#eff6ff',
                border: '1px solid #bfdbfe',
                padding: '3px 10px',
                borderRadius: '9999px',
                whiteSpace: 'nowrap',
              }}
            >
              {similarityLabel} match
            </span>
          </div>

          <h2
            id={`kb-match-title-${match.ticket_id}`}
            style={{
              margin: 0,
              fontSize: '1.0625rem',
              fontWeight: 600,
              color: '#0f172a',
              lineHeight: 1.4,
            }}
          >
            {match.title}
          </h2>
        </div>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            fontSize: '0.75rem',
            color: '#475569',
            borderTop: '1px solid #f1f5f9',
            paddingTop: '10px',
          }}
        >
          <span>Resolved Knowledge Base Entry</span>
          <span>Similarity: {similarityLabel}</span>
        </div>
      </article>
    </li>
  );
};
