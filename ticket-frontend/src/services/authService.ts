import { API_BASE_URL } from '../config/api.ts';
import { api, ApiError } from './api.ts';
import { getUserById } from './userService.ts';
import type { User } from '../types/user.ts';
import type { LoginCredentials, RegisterPayload, TokenResponse } from '../types/auth.ts';

const TOKEN_KEY = 'support_portal_token';
const USER_KEY = 'support_portal_user';

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(TOKEN_KEY, token);
}

export function removeToken(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(TOKEN_KEY);
}

export function getUser(): User | null {
  if (typeof window === 'undefined') return null;
  const userJson = localStorage.getItem(USER_KEY);
  if (!userJson) return null;
  try {
    return JSON.parse(userJson) as User;
  } catch {
    return null;
  }
}

export function setUser(user: User): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function removeUser(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(USER_KEY);
}

export function isAuthenticated(): boolean {
  return !!getToken();
}

/**
 * Decode JWT token payload safely.
 */
export function decodeToken(token: string): { sub?: string; exp?: number } | null {
  try {
    const parts = token.split('.');
    if (parts.length !== 3) return null;
    const base64Url = parts[1];
    const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join('')
    );
    return JSON.parse(jsonPayload) as { sub?: string; exp?: number };
  } catch {
    return null;
  }
}

/**
 * Log in using OAuth2 password flow (POST /token).
 * Takes email & password, requests token, fetches user profile, and caches both.
 */
export async function login(credentials: LoginCredentials): Promise<{ token: string; user: User }> {
  const cleanBase = API_BASE_URL.replace(/\/+$/, '');
  const formData = new URLSearchParams();
  formData.append('username', credentials.email.trim());
  formData.append('password', credentials.password);

  let response: Response;
  try {
    response = await fetch(`${cleanBase}/token`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        Accept: 'application/json, application/problem+json',
      },
      body: formData.toString(),
    });
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : 'Network error';
    throw new ApiError(`Unable to connect to the authentication service: ${msg}`, 0, 'Network Error');
  }

  const responseText = await response.text();
  let parsed: unknown = null;
  if (responseText.trim().length > 0) {
    try {
      parsed = JSON.parse(responseText);
    } catch {
      parsed = responseText;
    }
  }

  if (!response.ok) {
    let errorMessage = 'Invalid email or password.';
    if (parsed && typeof parsed === 'object') {
      const p = parsed as Record<string, unknown>;
      if (typeof p.detail === 'string') {
        errorMessage = p.detail;
      }
    }
    throw new ApiError(errorMessage, response.status, response.statusText);
  }

  const tokenData = parsed as TokenResponse;
  const token = tokenData.access_token;
  setToken(token);

  // Retrieve user information
  const payload = decodeToken(token);
  let user: User;

  if (payload?.sub) {
    try {
      user = await getUserById(Number(payload.sub));
    } catch {
      // Fallback user structure if getUserById fails
      user = {
        id: Number(payload.sub),
        name: credentials.email.split('@')[0],
        email: credentials.email,
        role: 'employee',
        created_at: new Date().toISOString(),
      };
    }
  } else {
    user = {
      id: 0,
      name: credentials.email.split('@')[0],
      email: credentials.email,
      role: 'employee',
      created_at: new Date().toISOString(),
    };
  }

  setUser(user);
  return { token, user };
}

/**
 * Register a new employee account (POST /auth/register).
 */
export async function register(payload: RegisterPayload): Promise<User> {
  return api.post<User>('/auth/register', {
    name: payload.name.trim(),
    email: payload.email.trim().toLowerCase(),
    password: payload.password,
  });
}

/**
 * Log out current user, clearing session tokens and user data.
 */
export function logout(): void {
  removeToken();
  removeUser();
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('auth:logout'));
  }
}

/**
 * Restore current session on page load.
 */
export async function restoreSession(): Promise<User | null> {
  const token = getToken();
  if (!token) {
    removeUser();
    return null;
  }

  // Check token expiry
  const payload = decodeToken(token);
  if (payload?.exp && payload.exp * 1000 < Date.now()) {
    logout();
    return null;
  }

  const cachedUser = getUser();
  if (cachedUser) {
    return cachedUser;
  }

  // If token exists but no cached user (e.g. Playwright route injection or first restore)
  if (payload?.sub) {
    try {
      const user = await getUserById(Number(payload.sub));
      setUser(user);
      return user;
    } catch {
      const user: User = {
        id: Number(payload.sub),
        name: 'Authenticated User',
        email: '',
        role: 'employee',
        created_at: new Date().toISOString(),
      };
      setUser(user);
      return user;
    }
  }

  return null;
}
