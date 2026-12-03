import { AI_SERVICE_URL, API_BASE_URL } from '../config/api.ts';
import type { TicketPriority } from '../types/ticket.ts';

export const VALID_CATEGORIES = ['Network', 'Hardware', 'Software', 'Account', 'General'] as const;
export type ValidCategory = (typeof VALID_CATEGORIES)[number];

export const VALID_PRIORITIES = ['low', 'medium', 'high'] as const;

export interface ParsedSuggestion {
  category: ValidCategory | null;
  priority: TicketPriority | null;
  explanation: string;
  rawText: string;
}

export interface LogSuggestionPayload {
  ticketId?: number | string;
  title?: string;
  suggestedCategory?: string;
  suggestedPriority?: string;
  selectedCategory?: string;
  selectedPriority?: string;
  action: 'accepted' | 'overridden';
  reason?: string;
}

/**
 * Safely parses Category, Priority, and Explanation from Gemini's response text.
 */
export function parseSuggestion(text: string): ParsedSuggestion {
  let category: ValidCategory | null = null;
  let priority: TicketPriority | null = null;

  // Match Category (supports **Category:** or Category:)
  const categoryMatch = text.match(/(?:\*{1,2})?Category(?:\*{1,2})?:?\s*(?:\*{1,2})?:?\s*([A-Za-z]+)/i);
  if (categoryMatch && categoryMatch[1]) {
    const rawCat = categoryMatch[1].trim();
    const matched = VALID_CATEGORIES.find((c) => c.toLowerCase() === rawCat.toLowerCase());
    if (matched) {
      category = matched;
    }
  }

  // Match Priority (supports **Priority:** or Priority:)
  const priorityMatch = text.match(/(?:\*{1,2})?Priority(?:\*{1,2})?:?\s*(?:\*{1,2})?:?\s*([A-Za-z]+)/i);
  if (priorityMatch && priorityMatch[1]) {
    const rawPri = priorityMatch[1].trim().toLowerCase();
    if (VALID_PRIORITIES.includes(rawPri as TicketPriority)) {
      priority = rawPri as TicketPriority;
    }
  }

  // Match Explanation
  let explanation: string;
  const explanationMatch = text.match(/(?:\*{1,2})?Explanation(?:\*{1,2})?:?\s*(?:\*{1,2})?:?\s*([\s\S]+)$/i);
  if (explanationMatch && explanationMatch[1]) {
    explanation = explanationMatch[1].replace(/^\*+|\*+$/g, '').trim();
  } else {
    explanation = text.trim();
  }

  return {
    category,
    priority,
    explanation,
    rawText: text,
  };
}

/**
 * Streams chat responses from the FastAPI Gemini endpoint (POST /chat) using fetch,
 * response.body.getReader(), and TextDecoder.
 */
export async function streamChat(
  message: string,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal
): Promise<string> {
  const url = `${API_BASE_URL}/chat`;
  let response: Response;

  try {
    response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ message }),
      signal,
    });
  } catch (err: unknown) {
    if (signal?.aborted) {
      throw new Error('Streaming was cancelled', { cause: err });
    }
    const msg = err instanceof Error ? err.message : 'Network error';
    throw new Error(`Unable to connect to FastAPI chat service (${msg})`, { cause: err });
  }

  if (!response.ok) {
    const errorText = await response.text();
    let detail = errorText;
    try {
      const parsed = JSON.parse(errorText);
      detail = parsed.detail || parsed.message || errorText;
    } catch {
      // Non-JSON response
    }
    throw new Error(`Chat error (${response.status}): ${detail}`);
  }

  if (!response.body) {
    throw new Error('ReadableStream not supported by the browser response.');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let accumulated = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      accumulated += chunk;
      onChunk(chunk);
    }
  } finally {
    reader.releaseLock();
  }

  return accumulated;
}

/**
 * Suggests ticket Category and Priority using FastAPI Gemini streaming endpoint.
 */
export async function streamTicketSuggestion(
  title: string,
  description: string,
  onChunk: (chunk: string) => void,
  signal?: AbortSignal
): Promise<string> {
  const prompt = [
    'You are a support ticket triage assistant. Analyze this ticket and suggest a Category and Priority.',
    `Title: ${title}`,
    `Description: ${description}`,
    '',
    'Available Categories: Network, Hardware, Software, Account, General',
    'Available Priorities: low, medium, high',
    '',
    'Format your response exactly as follows:',
    'Category: <Category>',
    'Priority: <Priority>',
    'Explanation: <Brief 1-2 sentence explanation>',
  ].join('\n');

  return streamChat(prompt, onChunk, signal);
}

export interface TriageMetadata {
  latency_ms: number;
  provider: string;
  status: 'success' | 'fallback';
  retries: number;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
}

export interface TriageResult {
  category: ValidCategory;
  priority: TicketPriority;
  explanation: string;
  suggested_reply: string;
  metadata: TriageMetadata;
}

/**
 * Invokes the FastAPI AI Triage endpoint (POST /api/v1/triage) to analyze
 * ticket category, priority, explanation, and draft reply.
 */
export async function triageTicket(
  title: string,
  description: string,
  signal?: AbortSignal
): Promise<TriageResult> {
  const url = `${API_BASE_URL}/api/v1/triage`;
  let response: Response;

  try {
    response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ title, description }),
      signal,
    });
  } catch (err: unknown) {
    if (signal?.aborted) {
      throw new Error('Triage request was cancelled', { cause: err });
    }
    const msg = err instanceof Error ? err.message : 'Network error';
    throw new Error(`Unable to connect to AI triage service (${msg})`, { cause: err });
  }

  if (!response.ok) {
    const errorText = await response.text();
    let detail = errorText;
    try {
      const parsed = JSON.parse(errorText);
      detail = parsed.detail || parsed.message || errorText;
    } catch {
      // Non-JSON response
    }
    throw new Error(`Triage error (${response.status}): ${detail}`);
  }

  return response.json();
}

/**
 * Logs accepted or overridden suggestion decisions to the AI service.
 */
export async function logSuggestionDecision(
  payload: LogSuggestionPayload
): Promise<{ success: boolean; message?: string }> {
  const url = `${AI_SERVICE_URL}/api/suggestions/log`;
  let response: Response;

  try {
    response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    });
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : 'Network error';
    throw new Error(`Unable to connect to AI suggestion logger (${msg})`, { cause: err });
  }

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Failed to log decision (HTTP ${response.status}): ${errorText}`);
  }

  return response.json();
}
