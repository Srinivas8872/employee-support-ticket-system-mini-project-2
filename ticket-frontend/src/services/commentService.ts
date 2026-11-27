import { api } from './api.ts';
import type { Comment, CommentCreatePayload } from '../types/comment.ts';

/**
 * Comment API service.
 * Handles all comment endpoints for tickets.
 */

/**
 * Retrieve all comments for a specific ticket ordered ascending by ID.
 *
 * Route: GET /api/v1/tickets/{ticketId}/comments
 */
export async function getComments(ticketId: number): Promise<Comment[]> {
  return api.get<Comment[]>(`/api/v1/tickets/${ticketId}/comments`);
}

/**
 * Add a new comment to a ticket.
 * Requires message and user_id.
 *
 * Route: POST /api/v1/tickets/{ticketId}/comments
 */
export async function addComment(
  ticketId: number,
  payload: CommentCreatePayload
): Promise<Comment> {
  return api.post<Comment>(`/api/v1/tickets/${ticketId}/comments`, payload);
}
