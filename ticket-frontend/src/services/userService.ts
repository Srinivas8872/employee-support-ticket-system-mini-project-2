import { api } from './api.ts';
import type { User, UserCreatePayload } from '../types/user.ts';

/**
 * User API service.
 * Interacts with verified backend user endpoints.
 * Allows ticket and comment forms to populate valid existing users.
 */

/**
 * Retrieve all users ordered by creation date.
 *
 * Route: GET /api/v1/users
 */
export async function getUsers(): Promise<User[]> {
  return api.get<User[]>('/api/v1/users');
}

/**
 * Retrieve a single user by ID.
 *
 * Route: GET /api/v1/users/{userId}
 */
export async function getUserById(userId: number): Promise<User> {
  return api.get<User>(`/api/v1/users/${userId}`);
}

/**
 * Create/register a new user.
 *
 * Route: POST /api/v1/users
 */
export async function createUser(payload: UserCreatePayload): Promise<User> {
  return api.post<User>('/api/v1/users', payload);
}

