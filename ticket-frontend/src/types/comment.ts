export interface Comment {
  id: number;
  message: string;
  ticket_id: number;
  user_id: number;
  created_at: string;
}

export interface CommentCreatePayload {
  message: string;
  user_id: number;
}
