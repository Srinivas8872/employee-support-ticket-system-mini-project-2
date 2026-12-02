import { api } from './api.ts';
import type { KnowledgeBaseSearchResponse } from '../types/knowledgeBase.ts';

export const DEFAULT_KB_TOP_K = 3;

/**
 * Format a [0, 1] similarity score as a clean percentage string.
 */
export function formatSimilarityPercent(score: number): string {
  const clamped = Math.max(0, Math.min(1, Number.isFinite(score) ? score : 0));
  const percent = clamped * 100;
  return Number.isInteger(percent) ? `${percent.toFixed(0)}%` : `${percent.toFixed(1)}%`;
}

/**
 * Search previously resolved support tickets using natural language.
 * Reuses the centralized API client, base URL, and JWT Bearer token handling.
 *
 * Route: POST /api/v1/knowledge-base/search
 */
export async function searchKnowledgeBase(
  query: string,
  topK: number = DEFAULT_KB_TOP_K
): Promise<KnowledgeBaseSearchResponse> {
  const trimmedQuery = query.trim();
  if (!trimmedQuery) {
    throw new Error('Please enter a search query describing the support issue.');
  }

  return api.post<KnowledgeBaseSearchResponse>('/api/v1/knowledge-base/search', {
    query: trimmedQuery,
    top_k: topK,
  });
}
