import {
  useEffect,
  useMemo,
  useState,
  type FC,
  type FormEvent,
} from 'react';
import { useChat } from '@ai-sdk/react';
import { DefaultChatTransport } from 'ai';
import { createTicket } from '../../services/ticketService.ts';
import { getUsers } from '../../services/userService.ts';
import { ApiError } from '../../services/api.ts';
import { AI_SERVICE_URL } from '../../config/api.ts';
import {
  parseSuggestion,
  logSuggestionDecision,
  streamTicketSuggestion,
  triageTicket,
  type ParsedSuggestion,
  type TriageResult,
} from '../../services/aiService.ts';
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

  // AI Suggestion states
  const [aiValidationError, setAiValidationError] = useState<string | null>(null);
  const [loggingFeedback, setLoggingFeedback] = useState<string | null>(null);
  const [loggingError, setLoggingError] = useState<string | null>(null);
  const [isLogging, setIsLogging] = useState<boolean>(false);

  // Activity 7: FastAPI Gemini Streaming state
  const [fastApiStreamText, setFastApiStreamText] = useState<string>('');
  const [isFastApiStreaming, setIsFastApiStreaming] = useState<boolean>(false);
  const [fastApiError, setFastApiError] = useState<string | null>(null);
  const [fastApiAbortController, setFastApiAbortController] = useState<AbortController | null>(null);
  const [activeSource, setActiveSource] = useState<'fastapi' | 'node' | null>(null);

  // FS06 Lab: AI Triage state
  const [triageResult, setTriageResult] = useState<TriageResult | null>(null);
  const [isTriaging, setIsTriaging] = useState<boolean>(false);
  const [triageError, setTriageError] = useState<string | null>(null);

  // Initialize Vercel AI SDK 7 useChat with DefaultChatTransport
  const transport = useMemo(
    () =>
      new DefaultChatTransport({
        api: `${AI_SERVICE_URL}/api/suggestions`,
        prepareSendMessagesRequest: ({ body, messages }) => ({
          body: {
            title: (body as Record<string, unknown>)?.title ?? '',
            description: (body as Record<string, unknown>)?.description ?? '',
            messages,
          },
        }),
      }),
    []
  );

  const { messages, sendMessage, status, stop, error: chatError, setMessages } = useChat({
    transport,
  });

  const isGenerating = status === 'submitted' || status === 'streaming';
  const isCurrentlyGenerating = isFastApiStreaming || isGenerating;

  // Extract streamed text from assistant response parts
  const assistantMessages = messages.filter((m) => m.role === 'assistant');
  const latestAssistant = assistantMessages[assistantMessages.length - 1];
  const nodeStreamedText = latestAssistant
    ? latestAssistant.parts
      .filter((p) => p.type === 'text')
      .map((p) => (p as { type: 'text'; text: string }).text)
      .join('')
    : '';

  const displayedStreamText = activeSource === 'fastapi' ? fastApiStreamText : nodeStreamedText;

  // Parse suggested category, priority, and explanation from streamed text
  const parsedSuggestion: ParsedSuggestion | null = useMemo(() => {
    if (!displayedStreamText) return null;
    return parseSuggestion(displayedStreamText);
  }, [displayedStreamText]);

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

  // Activity 7: FastAPI Gemini Streaming Suggestion Handler
  const handleFastApiSuggestion = async () => {
    setAiValidationError(null);
    setLoggingFeedback(null);
    setLoggingError(null);
    setFastApiError(null);

    const trimmedTitle = title.trim();
    const trimmedDesc = description.trim();

    if (!trimmedTitle) {
      setAiValidationError('Please enter a ticket title before requesting AI suggestions.');
      return;
    }

    if (!trimmedDesc) {
      setAiValidationError('Please provide a ticket description to get an accurate suggestion.');
      return;
    }

    setActiveSource('fastapi');
    setFastApiStreamText('');
    setIsFastApiStreaming(true);

    const controller = new AbortController();
    setFastApiAbortController(controller);

    try {
      await streamTicketSuggestion(
        trimmedTitle,
        trimmedDesc,
        (chunk) => {
          setFastApiStreamText((prev) => prev + chunk);
        },
        controller.signal
      );
    } catch (err: unknown) {
      if (!controller.signal.aborted) {
        const msg = err instanceof Error ? err.message : 'FastAPI stream failed';
        setFastApiError(msg);
      }
    } finally {
      setIsFastApiStreaming(false);
      setFastApiAbortController(null);
    }
  };

  // Activity 6: Node.js AI SDK Suggestion Handler
  const handleRequestSuggestion = async () => {
    setActiveSource('node');
    setAiValidationError(null);
    setLoggingFeedback(null);
    setLoggingError(null);
    setFastApiError(null);

    const trimmedTitle = title.trim();
    const trimmedDesc = description.trim();

    if (!trimmedTitle) {
      setAiValidationError('Please enter a ticket title before requesting AI suggestions.');
      return;
    }

    if (!trimmedDesc) {
      setAiValidationError('Please provide a ticket description to get an accurate suggestion.');
      return;
    }

    // Clear prior messages for repeated request
    setMessages([]);

    try {
      await sendMessage(
        { text: 'Suggest category and priority for this ticket.' },
        {
          body: {
            title: trimmedTitle,
            description: trimmedDesc,
          },
        }
      );
    } catch {
      // Stream errors are surfaced via chatError
    }
  };

  const handleStopGeneration = () => {
    if (activeSource === 'fastapi') {
      fastApiAbortController?.abort();
      setIsFastApiStreaming(false);
    } else {
      stop();
    }
  };

  // FS06 Lab: AI Triage Handlers
  const handleGenerateTriage = async () => {
    setAiValidationError(null);
    setLoggingFeedback(null);
    setLoggingError(null);
    setTriageError(null);

    const trimmedTitle = title.trim();
    const trimmedDesc = description.trim();

    if (!trimmedTitle) {
      setAiValidationError('Please enter a ticket title before generating AI triage.');
      return;
    }

    if (!trimmedDesc) {
      setAiValidationError('Please provide a ticket description to generate accurate AI triage.');
      return;
    }

    setIsTriaging(true);
    try {
      const result = await triageTicket(trimmedTitle, trimmedDesc);
      setTriageResult(result);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'AI triage failed';
      setTriageError(msg);
    } finally {
      setIsTriaging(false);
    }
  };

  const handleAcceptTriage = async () => {
    if (!triageResult) return;
    setCategory(triageResult.category);
    setPriority(triageResult.priority);
    if (formErrors.category) {
      setFormErrors((prev) => ({ ...prev, category: undefined }));
    }

    setIsLogging(true);
    try {
      await logSuggestionDecision({
        title: title.trim(),
        suggestedCategory: triageResult.category,
        suggestedPriority: triageResult.priority,
        selectedCategory: triageResult.category,
        selectedPriority: triageResult.priority,
        action: 'accepted',
        reason: triageResult.explanation,
      });
      setLoggingFeedback('✓ AI Triage accepted: category and priority applied to form.');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Logging failed';
      setLoggingError(`Triage applied to form, but logging failed: ${msg}`);
    } finally {
      setIsLogging(false);
    }
  };

  const handleOverrideTriage = async () => {
    if (!triageResult) return;
    setIsLogging(true);
    try {
      await logSuggestionDecision({
        title: title.trim(),
        suggestedCategory: triageResult.category,
        suggestedPriority: triageResult.priority,
        selectedCategory: category.trim() || 'Manual Selection',
        selectedPriority: priority,
        action: 'overridden',
        reason: 'User manual edit/override',
      });
      setLoggingFeedback('✓ Custom manual triage values preserved.');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Logging failed';
      setLoggingError(`Override logging failed: ${msg}`);
    } finally {
      setIsLogging(false);
    }
  };

  // Accept Suggestion Handler
  const handleAcceptSuggestion = async () => {
    if (!parsedSuggestion) return;
    setLoggingFeedback(null);
    setLoggingError(null);

    if (parsedSuggestion.category) {
      setCategory(parsedSuggestion.category);
      if (formErrors.category) {
        setFormErrors((prev) => ({ ...prev, category: undefined }));
      }
    }

    if (parsedSuggestion.priority) {
      setPriority(parsedSuggestion.priority);
    }

    setIsLogging(true);
    try {
      await logSuggestionDecision({
        title: title.trim(),
        suggestedCategory: parsedSuggestion.category ?? undefined,
        suggestedPriority: parsedSuggestion.priority ?? undefined,
        selectedCategory: parsedSuggestion.category ?? category ?? undefined,
        selectedPriority: parsedSuggestion.priority ?? priority,
        action: 'accepted',
      });
      setLoggingFeedback('✓ Suggestion accepted and applied to form (decision logged).');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Logging failed';
      setLoggingError(`Suggestion applied to form, but logging failed: ${msg}`);
    } finally {
      setIsLogging(false);
    }
  };

  // Override Suggestion Handler
  const handleOverrideSuggestion = async () => {
    if (!parsedSuggestion) return;
    setLoggingFeedback(null);
    setLoggingError(null);

    setIsLogging(true);
    try {
      await logSuggestionDecision({
        title: title.trim(),
        suggestedCategory: parsedSuggestion.category ?? undefined,
        suggestedPriority: parsedSuggestion.priority ?? undefined,
        selectedCategory: category.trim() || 'Manual Selection',
        selectedPriority: priority,
        action: 'overridden',
      });
      setLoggingFeedback('✓ Kept your custom values (override decision logged).');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Logging failed';
      setLoggingError(`Failed to log override decision: ${msg}`);
    } finally {
      setIsLogging(false);
    }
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

        {/* AI Suggestion Request Trigger */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-start', flexWrap: 'wrap', gap: '8px' }}>
            {/* FS06 Lab: AI Triage Button */}
            <Button
              id="ai-triage-button"
              type="button"
              variant="primary"
              onClick={handleGenerateTriage}
              disabled={isSubmitting || isTriaging || isCurrentlyGenerating}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                backgroundColor: '#059669',
                borderColor: '#047857',
                color: '#ffffff',
                fontWeight: 600,
                fontSize: '0.875rem',
                padding: '8px 16px',
              }}
            >
              {isTriaging ? (
                <>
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
                    aria-hidden="true"
                  />
                  Analyzing Triage...
                </>
              ) : (
                <>
                  <span aria-hidden="true">🎯</span> Generate AI Triage
                </>
              )}
            </Button>

            {/* Activity 7: FastAPI Gemini Streaming Button */}
            <Button
              id="fastapi-ai-suggest-button"
              type="button"
              variant="outline"
              onClick={handleFastApiSuggestion}
              disabled={isSubmitting || isTriaging || isCurrentlyGenerating}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                borderColor: '#2563eb',
                color: '#1d4ed8',
                backgroundColor: '#eff6ff',
                fontWeight: 600,
                fontSize: '0.875rem',
                padding: '8px 16px',
              }}
            >
              {isFastApiStreaming ? (
                <>
                  <span
                    style={{
                      width: '14px',
                      height: '14px',
                      border: '2px solid #1d4ed8',
                      borderTopColor: 'transparent',
                      borderRadius: '50%',
                      display: 'inline-block',
                      animation: 'spin 0.8s linear infinite',
                    }}
                    aria-hidden="true"
                  />
                  Streaming from FastAPI...
                </>
              ) : (
                <>
                  <span aria-hidden="true">⚡</span> FastAPI Gemini Stream
                </>
              )}
            </Button>

            {/* Activity 6: Node.js AI SDK Button */}
            <Button
              id="ai-suggest-button"
              type="button"
              variant="outline"
              onClick={handleRequestSuggestion}
              disabled={isSubmitting || isTriaging || isCurrentlyGenerating}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '8px',
                borderColor: '#6366f1',
                color: '#4f46e5',
                backgroundColor: '#f5f3ff',
                fontWeight: 600,
                fontSize: '0.875rem',
                padding: '8px 16px',
              }}
            >
              {isGenerating ? (
                <>
                  <span
                    style={{
                      width: '14px',
                      height: '14px',
                      border: '2px solid #4f46e5',
                      borderTopColor: 'transparent',
                      borderRadius: '50%',
                      display: 'inline-block',
                      animation: 'spin 0.8s linear infinite',
                    }}
                    aria-hidden="true"
                  />
                  Generating AI Suggestions...
                </>
              ) : (
                <>
                  <span aria-hidden="true">✨</span> AI Suggest Category & Priority
                </>
              )}
            </Button>

            {isCurrentlyGenerating && (
              <Button
                id="ai-stop-button"
                type="button"
                variant="secondary"
                onClick={handleStopGeneration}
                style={{ padding: '6px 12px', fontSize: '0.8125rem' }}
              >
                Stop Generation
              </Button>
            )}
          </div>

          {/* AI Validation Warning */}
          {aiValidationError && (
            <Alert
              type="warning"
              message={aiValidationError}
            />
          )}

          {/* AI Triage Error */}
          {triageError && (
            <Alert
              type="error"
              title="AI Triage Service Error"
              message={triageError}
            />
          )}

          {/* AI Service Error */}
          {fastApiError && (
            <Alert
              type="error"
              title="FastAPI Chat Error"
              message={fastApiError}
            />
          )}

          {/* AI Chat Error */}
          {chatError && (
            <Alert
              type="error"
              title="AI Service Error"
              message={chatError.message || 'Unable to connect to AI suggestion service.'}
            />
          )}

          {/* FS06 Lab: AI Triage Results Panel */}
          {triageResult && (
            <div
              id="ai-triage-panel"
              style={{
                backgroundColor: triageResult.metadata.status === 'fallback' ? '#fffbeb' : '#f0fdf4',
                border: '1px solid',
                borderColor: triageResult.metadata.status === 'fallback' ? '#fde68a' : '#bbf7d0',
                borderLeft: '4px solid',
                borderLeftColor: triageResult.metadata.status === 'fallback' ? '#f59e0b' : '#10b981',
                borderRadius: '8px',
                padding: '16px',
                display: 'flex',
                flexDirection: 'column',
                gap: '12px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                <span style={{ fontSize: '0.875rem', fontWeight: 700, color: '#0f172a', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span>🎯</span> AI Triage Assessment
                </span>
                <span
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 600,
                    padding: '3px 10px',
                    borderRadius: '9999px',
                    backgroundColor: triageResult.metadata.status === 'fallback' ? '#fef3c7' : '#dcfce7',
                    color: triageResult.metadata.status === 'fallback' ? '#b45309' : '#15803d',
                  }}
                >
                  {triageResult.metadata.status === 'fallback'
                    ? '⚠️ Manual Fallback (AI Unavailable)'
                    : '✓ AI Triage Complete'}
                </span>
              </div>

              {/* Triage Metrics Bar */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '12px',
                  flexWrap: 'wrap',
                  fontSize: '0.75rem',
                  color: '#64748b',
                  backgroundColor: '#ffffff',
                  padding: '6px 12px',
                  borderRadius: '6px',
                  border: '1px solid #e2e8f0',
                }}
              >
                <span>⚡ Latency: <strong>{triageResult.metadata.latency_ms} ms</strong></span>
                <span>•</span>
                <span>Tokens: Prompt: <strong>{triageResult.metadata.prompt_tokens ?? 'N/A'}</strong> | Completion: <strong>{triageResult.metadata.completion_tokens ?? 'N/A'}</strong> | Total: <strong>{triageResult.metadata.total_tokens ?? 'N/A'}</strong></span>
                {triageResult.metadata.retries > 0 && (
                  <>
                    <span>•</span>
                    <span>Retries: <strong>{triageResult.metadata.retries}</strong></span>
                  </>
                )}
              </div>

              {/* Triage Output Summary */}
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
                  gap: '10px',
                }}
              >
                <div style={{ backgroundColor: '#ffffff', padding: '10px 12px', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>Suggested Category</div>
                  <strong id="triage-category" style={{ fontSize: '0.9375rem', color: '#0f172a' }}>
                    {triageResult.category}
                  </strong>
                </div>

                <div style={{ backgroundColor: '#ffffff', padding: '10px 12px', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>Suggested Priority</div>
                  <strong id="triage-priority" style={{ fontSize: '0.9375rem', color: '#0f172a', textTransform: 'capitalize' }}>
                    {triageResult.priority}
                  </strong>
                </div>
              </div>

              {/* Explanation */}
              <div style={{ backgroundColor: '#ffffff', padding: '10px 12px', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                <div style={{ fontSize: '0.75rem', color: '#64748b', marginBottom: '4px' }}>Triage Justification</div>
                <div id="triage-explanation" style={{ fontSize: '0.8125rem', color: '#334155', lineHeight: 1.5 }}>
                  {triageResult.explanation}
                </div>
              </div>

              {/* Suggested Employee Reply */}
              <div style={{ backgroundColor: '#ffffff', padding: '10px 12px', borderRadius: '6px', border: '1px solid #e2e8f0' }}>
                <div style={{ fontSize: '0.75rem', color: '#64748b', marginBottom: '4px' }}>Suggested Employee Reply</div>
                <div id="triage-suggested-reply" style={{ fontSize: '0.8125rem', color: '#334155', lineHeight: 1.5, whiteSpace: 'pre-wrap' }}>
                  {triageResult.suggested_reply}
                </div>
              </div>

              {/* Actions: Accept vs Edit/Override */}
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', paddingTop: '4px', flexWrap: 'wrap' }}>
                <Button
                  id="triage-accept-button"
                  type="button"
                  variant="primary"
                  onClick={handleAcceptTriage}
                  disabled={isLogging || isSubmitting}
                  style={{ padding: '7px 14px', fontSize: '0.8125rem' }}
                >
                  Accept Triage
                </Button>
                <Button
                  id="triage-override-button"
                  type="button"
                  variant="outline"
                  onClick={handleOverrideTriage}
                  disabled={isLogging || isSubmitting}
                  style={{ padding: '7px 14px', fontSize: '0.8125rem' }}
                >
                  Edit / Override
                </Button>
              </div>
            </div>
          )}

          {/* Streamed AI Suggestion Panel */}
          {(isCurrentlyGenerating || displayedStreamText) && (
            <div
              id="ai-suggestion-panel"
              style={{
                backgroundColor: '#f8fafc',
                border: '1px solid #cbd5e1',
                borderLeft: '4px solid #6366f1',
                borderRadius: '8px',
                padding: '16px',
                display: 'flex',
                flexDirection: 'column',
                gap: '12px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <span style={{ fontSize: '0.875rem', fontWeight: 700, color: '#1e293b', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span>🤖</span> AI Recommendation
                </span>
                <span
                  style={{
                    fontSize: '0.75rem',
                    fontWeight: 600,
                    padding: '2px 8px',
                    borderRadius: '9999px',
                    backgroundColor: isCurrentlyGenerating ? '#e0f2fe' : '#dcfce7',
                    color: isCurrentlyGenerating ? '#0369a1' : '#15803d',
                  }}
                >
                  {isCurrentlyGenerating ? 'Analyzing ticket...' : 'Analysis Complete'}
                </span>
              </div>

              {/* Progressive Streamed Text */}
              <div
                id="ai-streamed-text"
                style={{
                  fontSize: '0.875rem',
                  lineHeight: 1.5,
                  color: '#334155',
                  backgroundColor: '#ffffff',
                  padding: '12px',
                  borderRadius: '6px',
                  border: '1px solid #e2e8f0',
                  whiteSpace: 'pre-wrap',
                }}
              >
                {displayedStreamText}
                {isCurrentlyGenerating && (
                  <span
                    style={{
                      display: 'inline-block',
                      width: '6px',
                      height: '14px',
                      backgroundColor: '#6366f1',
                      marginLeft: '4px',
                      verticalAlign: 'middle',
                      animation: 'pulse 1s infinite',
                    }}
                    aria-hidden="true"
                  />
                )}
              </div>

              {/* Extracted Suggestion Summary */}
              {parsedSuggestion && (parsedSuggestion.category || parsedSuggestion.priority) && (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '12px',
                    flexWrap: 'wrap',
                    padding: '10px 12px',
                    backgroundColor: '#ffffff',
                    borderRadius: '6px',
                    border: '1px solid #e2e8f0',
                  }}
                >
                  {parsedSuggestion.category && (
                    <div style={{ fontSize: '0.8125rem' }}>
                      <span style={{ color: '#64748b' }}>Suggested Category: </span>
                      <strong id="ai-suggested-category" style={{ color: '#0f172a' }}>
                        {parsedSuggestion.category}
                      </strong>
                    </div>
                  )}

                  {parsedSuggestion.priority && (
                    <div style={{ fontSize: '0.8125rem' }}>
                      <span style={{ color: '#64748b' }}>Suggested Priority: </span>
                      <strong id="ai-suggested-priority" style={{ color: '#0f172a', textTransform: 'capitalize' }}>
                        {parsedSuggestion.priority}
                      </strong>
                    </div>
                  )}
                </div>
              )}

              {/* Action Buttons: Accept Suggestion vs. Override */}
              {!isCurrentlyGenerating && parsedSuggestion && (parsedSuggestion.category || parsedSuggestion.priority) && (
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', paddingTop: '4px', flexWrap: 'wrap' }}>
                  <Button
                    id="ai-accept-button"
                    type="button"
                    variant="primary"
                    onClick={handleAcceptSuggestion}
                    disabled={isLogging || isSubmitting}
                    style={{ padding: '7px 14px', fontSize: '0.8125rem' }}
                  >
                    Accept Suggestion
                  </Button>
                  <Button
                    id="ai-override-button"
                    type="button"
                    variant="outline"
                    onClick={handleOverrideSuggestion}
                    disabled={isLogging || isSubmitting}
                    style={{ padding: '7px 14px', fontSize: '0.8125rem' }}
                  >
                    Override
                  </Button>
                </div>
              )}

              {/* Logging Feedback / Error Status */}
              {loggingFeedback && (
                <div
                  id="ai-logging-feedback"
                  role="status"
                  style={{
                    fontSize: '0.8125rem',
                    color: '#166534',
                    backgroundColor: '#f0fdf4',
                    border: '1px solid #bbf7d0',
                    padding: '6px 10px',
                    borderRadius: '4px',
                    fontWeight: 500,
                  }}
                >
                  {loggingFeedback}
                </div>
              )}

              {loggingError && (
                <div
                  id="ai-logging-error"
                  role="alert"
                  style={{
                    fontSize: '0.8125rem',
                    color: '#dc2626',
                    backgroundColor: '#fef2f2',
                    border: '1px solid #fecaca',
                    padding: '6px 10px',
                    borderRadius: '4px',
                    fontWeight: 500,
                  }}
                >
                  {loggingError}
                </div>
              )}
            </div>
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
