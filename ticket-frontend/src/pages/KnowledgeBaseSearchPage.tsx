import { useRef, useState, type ChangeEvent, type FC, type FormEvent } from 'react';
import { ApiError } from '../services/api.ts';
import { DEFAULT_KB_TOP_K, searchKnowledgeBase } from '../services/knowledgeBaseService.ts';
import type { AppView, SimilarTicketMatch } from '../types/knowledgeBase.ts';
import type { User } from '../types/user.ts';
import { Header } from '../components/layout/Header.tsx';
import { PageContainer } from '../components/layout/PageContainer.tsx';
import { Button } from '../components/common/Button.tsx';
import { Spinner } from '../components/common/Spinner.tsx';
import { Alert } from '../components/common/Alert.tsx';
import { SimilarTicketCard } from '../components/knowledge-base/SimilarTicketCard.tsx';

interface KnowledgeBaseSearchPageProps {
  currentUser?: User | null;
  onLogout?: () => void;
  onNavigate?: (view: AppView) => void;
}

function getFriendlySearchError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 401) {
      return 'Your session has expired. Please sign in again.';
    }
    if (err.status === 422) {
      return 'Please enter a valid search query between 1 and 1000 characters.';
    }
    if (err.status === 503) {
      return err.message || 'AI Knowledge Base Search is temporarily unavailable. Please try again shortly.';
    }
    return err.message || 'Unable to complete knowledge-base search.';
  }
  if (err instanceof Error) {
    return err.message;
  }
  return 'An unexpected error occurred while searching the knowledge base.';
}

export const KnowledgeBaseSearchPage: FC<KnowledgeBaseSearchPageProps> = ({
  currentUser,
  onLogout,
  onNavigate,
}) => {
  const [queryInput, setQueryInput] = useState<string>('');
  const [lastSearchedQuery, setLastSearchedQuery] = useState<string>('');
  const [results, setResults] = useState<SimilarTicketMatch[]>([]);
  const [totalResults, setTotalResults] = useState<number>(0);
  const [isSearching, setIsSearching] = useState<boolean>(false);
  const [hasSearched, setHasSearched] = useState<boolean>(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const inputRef = useRef<HTMLInputElement | null>(null);

  const executeSearch = async (rawQuery: string) => {
    const trimmed = rawQuery.trim();
    if (!trimmed) {
      setValidationError('Please enter a support issue description before searching.');
      inputRef.current?.focus();
      return;
    }

    setValidationError(null);
    setApiError(null);
    setIsSearching(true);

    try {
      const response = await searchKnowledgeBase(trimmed, DEFAULT_KB_TOP_K);
      const boundedResults = response.results.slice(0, DEFAULT_KB_TOP_K);
      setResults(boundedResults);
      setTotalResults(boundedResults.length);
      setLastSearchedQuery(response.query || trimmed);
      setHasSearched(true);
    } catch (err: unknown) {
      setApiError(getFriendlySearchError(err));
      setResults([]);
      setTotalResults(0);
      setHasSearched(true);
    } finally {
      setIsSearching(false);
    }
  };

  const handleSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (isSearching) return;
    void executeSearch(queryInput);
  };

  const handleInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const nextValue = e.target.value;
    setQueryInput(nextValue);
    if (validationError && nextValue.trim().length > 0) {
      setValidationError(null);
    }
  };

  const handleRetry = () => {
    void executeSearch(queryInput || lastSearchedQuery);
  };

  return (
    <div style={{ backgroundColor: '#f8fafc', minHeight: '100vh', width: '100%' }}>
      <Header
        currentUser={currentUser}
        onLogout={onLogout}
        activeView="knowledge-base"
        onNavigate={onNavigate}
      />

      <PageContainer>
        <section style={{ marginBottom: '24px' }}>
          <h1
            id="kb-search-heading"
            style={{
              margin: '0 0 6px 0',
              fontSize: '1.75rem',
              fontWeight: 700,
              color: '#0f172a',
              letterSpacing: '-0.025em',
            }}
          >
            AI Knowledge Base Search
          </h1>
          <p
            style={{
              margin: 0,
              fontSize: '0.9375rem',
              color: '#475569',
            }}
          >
            Search previously resolved support tickets using natural language to find similar past resolutions.
          </p>
        </section>

        {/* Search Form Container */}
        <section
          style={{
            backgroundColor: '#ffffff',
            border: '1px solid #e2e8f0',
            borderRadius: '10px',
            padding: '24px',
            marginBottom: '24px',
            boxShadow: '0 1px 2px 0 rgba(0, 0, 0, 0.04)',
          }}
        >
          <search>
            <form
              onSubmit={handleSubmit}
              noValidate
              aria-labelledby="kb-search-heading"
              style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}
            >
              <label
                htmlFor="kb-search-input"
                style={{
                  fontSize: '0.875rem',
                  fontWeight: 600,
                  color: '#334155',
                }}
              >
                Describe the support issue
              </label>

              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  gap: '12px',
                  alignItems: 'stretch',
                }}
              >
                <input
                  ref={inputRef}
                  id="kb-search-input"
                  name="query"
                  type="search"
                  value={queryInput}
                  onChange={handleInputChange}
                  maxLength={1000}
                  required
                  enterKeyHint="search"
                  autoComplete="off"
                  placeholder="e.g. Laptop cannot connect to office Wi-Fi"
                  aria-invalid={validationError ? true : undefined}
                  aria-describedby={validationError ? 'kb-query-error' : 'kb-search-help'}
                  style={{
                    flex: '1 1 280px',
                    minHeight: '44px',
                    padding: '10px 14px',
                    fontSize: '1rem',
                    borderRadius: '6px',
                    border: validationError ? '1px solid #dc2626' : '1px solid #94a3b8',
                    backgroundColor: '#ffffff',
                    color: '#0f172a',
                  }}
                />

                <Button
                  id="kb-search-submit"
                  type="submit"
                  variant="primary"
                  isLoading={isSearching}
                  style={{ minHeight: '44px', padding: '10px 20px', fontSize: '0.9375rem' }}
                >
                  Search
                </Button>
              </div>

              {validationError ? (
                <p
                  id="kb-query-error"
                  role="alert"
                  style={{
                    margin: 0,
                    fontSize: '0.8125rem',
                    fontWeight: 600,
                    color: '#dc2626',
                  }}
                >
                  {validationError}
                </p>
              ) : (
                <p
                  id="kb-search-help"
                  style={{
                    margin: 0,
                    fontSize: '0.8125rem',
                    color: '#64748b',
                  }}
                >
                  Press Enter or click Search to find up to {DEFAULT_KB_TOP_K} similar resolved tickets.
                </p>
              )}
            </form>
          </search>
        </section>

        {/* Loading State */}
        {isSearching && (
          <div
            id="kb-loading-state"
            aria-busy="true"
            style={{
              backgroundColor: '#ffffff',
              border: '1px solid #e2e8f0',
              borderRadius: '10px',
              padding: '32px 24px',
            }}
          >
            <Spinner label="Searching resolved tickets..." size="large" />
          </div>
        )}

        {/* API Error State */}
        {!isSearching && apiError && (
          <Alert
            type="error"
            title="Unable to search the knowledge base"
            message={apiError}
            onRetry={handleRetry}
            actionText="Try Again"
          />
        )}

        {/* Initial Idle Guidance State */}
        {!isSearching && !apiError && !hasSearched && (
          <div
            id="kb-initial-state"
            style={{
              backgroundColor: '#ffffff',
              border: '1px dashed #cbd5e1',
              borderRadius: '12px',
              padding: '44px 24px',
              textAlign: 'center',
            }}
          >
            <h2
              style={{
                margin: '0 0 8px 0',
                fontSize: '1.125rem',
                fontWeight: 600,
                color: '#1e293b',
              }}
            >
              Ready to Search Resolved Tickets
            </h2>
            <p
              style={{
                margin: '0 auto',
                maxWidth: '480px',
                fontSize: '0.875rem',
                color: '#64748b',
                lineHeight: 1.5,
              }}
            >
              Describe an employee issue above to surface semantically similar resolved tickets with category, priority, and similarity match percentages.
            </p>
          </div>
        )}

        {/* Empty Results State */}
        {!isSearching && !apiError && hasSearched && results.length === 0 && (
          <div
            id="kb-empty-state"
            role="status"
            aria-live="polite"
            style={{
              backgroundColor: '#ffffff',
              border: '1px dashed #cbd5e1',
              borderRadius: '12px',
              padding: '44px 24px',
              textAlign: 'center',
            }}
          >
            <p
              style={{
                margin: '0 0 6px 0',
                fontSize: '0.875rem',
                fontWeight: 600,
                color: '#475569',
              }}
            >
              0 results found
            </p>
            <h2
              style={{
                margin: '0 0 8px 0',
                fontSize: '1.125rem',
                fontWeight: 600,
                color: '#1e293b',
              }}
            >
              No matching resolved tickets found
            </h2>
            <p
              style={{
                margin: '0 auto',
                maxWidth: '460px',
                fontSize: '0.875rem',
                color: '#64748b',
                lineHeight: 1.5,
              }}
            >
              No resolved knowledge-base entries matched &ldquo;{lastSearchedQuery}&rdquo;. Try broader keywords or different symptoms.
            </p>
          </div>
        )}

        {/* Results Grid */}
        {!isSearching && !apiError && hasSearched && results.length > 0 && (
          <section aria-labelledby="kb-results-summary">
            <div
              role="status"
              aria-live="polite"
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '8px',
                marginBottom: '16px',
              }}
            >
              <h2
                id="kb-results-summary"
                style={{
                  margin: 0,
                  fontSize: '1.0625rem',
                  fontWeight: 600,
                  color: '#0f172a',
                }}
              >
                Showing {totalResults} {totalResults === 1 ? 'result' : 'results'}
              </h2>
              <span style={{ fontSize: '0.8125rem', color: '#475569' }}>
                Query: &ldquo;{lastSearchedQuery}&rdquo;
              </span>
            </div>

            <ul
              id="kb-results-list"
              role="list"
              style={{
                listStyle: 'none',
                padding: 0,
                margin: 0,
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
                gap: '16px',
              }}
            >
              {results.map((match) => (
                <SimilarTicketCard key={match.ticket_id} match={match} />
              ))}
            </ul>
          </section>
        )}
      </PageContainer>
    </div>
  );
};
