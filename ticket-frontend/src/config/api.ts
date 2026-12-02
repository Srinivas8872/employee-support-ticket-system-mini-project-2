/**
 * Centralized API configuration.
 * Reads environment variables configured via Vite.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://localhost:8000';

export const AI_SERVICE_URL: string =
  (import.meta.env.VITE_AI_SERVICE_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://localhost:3001';
