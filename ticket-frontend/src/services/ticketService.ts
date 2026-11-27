import { api } from './api.ts';
import type {
  PaginatedTicketsResponse,
  Ticket,
  TicketCreatePayload,
  TicketPatchPayload,
  TicketQueryParams,
} from '../types/ticket.ts';

/**
 * Ticket API service.
 * Handles all ticket endpoints verified against the FastAPI backend.
 */

/**
 * Fetch a paginated and optionally filtered list of tickets.
 * Converts frontend page number (1-based) to backend skip: skip = (page - 1) * limit.
 *
 * Route: GET /api/v1/tickets
 */
export async function getTickets(
  params: TicketQueryParams = {}
): Promise<PaginatedTicketsResponse> {
  const limit = params.limit ?? 10;
  const page = params.page && params.page > 0 ? params.page : 1;
  const skip = (page - 1) * limit;

  const queryParams: Record<string, string | number | undefined> = {
    skip,
    limit,
    status: params.status,
    priority: params.priority,
  };

  return api.get<PaginatedTicketsResponse>('/api/v1/tickets', queryParams);
}

/**
 * Retrieve a single ticket by ID.
 *
 * Route: GET /api/v1/tickets/{ticketId}
 */
export async function getTicketById(ticketId: number): Promise<Ticket> {
  return api.get<Ticket>(`/api/v1/tickets/${ticketId}`);
}

/**
 * Create a new ticket.
 * Requires title, category, and user_id.
 * priority defaults to 'low' and status defaults to 'open' on the backend.
 *
 * Route: POST /api/v1/tickets
 */
export async function createTicket(
  payload: TicketCreatePayload
): Promise<Ticket> {
  return api.post<Ticket>('/api/v1/tickets', payload);
}

/**
 * Partially update a ticket.
 *
 * Route: PATCH /api/v1/tickets/{ticketId}
 */
export async function updateTicket(
  ticketId: number,
  payload: TicketPatchPayload
): Promise<Ticket> {
  return api.patch<Ticket>(`/api/v1/tickets/${ticketId}`, payload);
}

/**
 * Delete a ticket by ID.
 * Cascades to associated comments on the backend.
 *
 * Route: DELETE /api/v1/tickets/{ticketId}
 */
export async function deleteTicket(ticketId: number): Promise<void> {
  return api.delete<void>(`/api/v1/tickets/${ticketId}`);
}
