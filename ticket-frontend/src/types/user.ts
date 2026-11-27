export type UserRole = 'employee' | 'support_staff';

export interface User {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  created_at: string;
}

export interface UserCreatePayload {
  name: string;
  email: string;
  role: UserRole;
}

