import type { TicketPriority } from './ticket.ts';

export type AppView = 'tickets' | 'knowledge-base';

export interface KnowledgeBaseSearchRequest {
  query: string;
  top_k?: number;
}

export interface SimilarTicketMatch {
  ticket_id: number;
  title: string;
  category: string;
  priority: TicketPriority | string;
  similarity_score: number;
}

export interface KnowledgeBaseSearchResponse {
  query: string;
  top_k: number;
  total_results: number;
  results: SimilarTicketMatch[];
}
