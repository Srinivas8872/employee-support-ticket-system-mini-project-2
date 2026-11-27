export type TicketPriority = 'low' | 'medium' | 'high';

export type TicketStatus =
  | 'open'
  | 'in_progress'
  | 'resolved'
  | 'closed';

export interface Ticket {
  id: number;
  title: string;
  description: string | null;
  category: string;
  priority: TicketPriority;
  status: TicketStatus;
  user_id: number;
  created_at: string;
  updated_at: string;
  sla_deadline: string;
  is_overdue: boolean;
}

export interface TicketCreatePayload {
  title: string;
  category: string;
  user_id: number;
  description?: string | null;
  priority?: TicketPriority;
}

export interface TicketPatchPayload {
  title?: string;
  description?: string | null;
  category?: string;
  priority?: TicketPriority;
  status?: TicketStatus;
}

export interface PaginatedTicketsResponse {
  items: Ticket[];
  total: number;
  skip: number;
  limit: number;
}

export interface TicketQueryParams {
  status?: TicketStatus;
  priority?: TicketPriority;
  page?: number;
  limit?: number;
}
