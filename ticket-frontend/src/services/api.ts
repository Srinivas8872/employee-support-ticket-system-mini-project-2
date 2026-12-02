import { API_BASE_URL } from '../config/api.ts';
import type { ProblemDetails } from '../types/api.ts';

/**
 * Custom error class for API request failures.
 * Encapsulates HTTP status code, standard error message, and optional RFC 7807 Problem Details.
 */
export class ApiError extends Error {
  public readonly status: number;
  public readonly statusText?: string;
  public readonly problemDetails?: ProblemDetails;

  constructor(
    message: string,
    status: number,
    statusText?: string,
    problemDetails?: ProblemDetails
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.statusText = statusText;
    this.problemDetails = problemDetails;
  }
}

export type QueryParamValue = string | number | boolean | undefined | null;

export interface RequestOptions extends Omit<RequestInit, 'body'> {
  params?: Record<string, QueryParamValue>;
  body?: unknown;
}

/**
 * Builds a full URL with query parameters attached.
 */
function buildUrl(
  endpoint: string,
  params?: Record<string, QueryParamValue>
): string {
  const cleanBase = API_BASE_URL.replace(/\/+$/, '');
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = new URL(`${cleanBase}${cleanEndpoint}`);

  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) {
        url.searchParams.append(key, String(value));
      }
    }
  }

  return url.toString();
}

/**
 * Centralized HTTP request function.
 * Supports GET, POST, PATCH, and DELETE.
 * Handles JSON serialization, RFC 7807 Problem Details parsing, HTTP 204 No Content,
 * and graceful network failure reporting.
 */
export async function apiRequest<T = void>(
  endpoint: string,
  options: RequestOptions = {}
): Promise<T> {
  const { params, body, headers: customHeaders, ...customOptions } = options;
  const targetUrl = buildUrl(endpoint, params);

  const headers: Record<string, string> = {
    Accept: 'application/json, application/problem+json',
    ...(customHeaders as Record<string, string> | undefined),
  };

  // Automatically attach Authorization header if user is authenticated
  if (typeof window !== 'undefined') {
    const token = localStorage.getItem('support_portal_token');
    const hasAuthHeader = Object.keys(headers).some(
      (h) => h.toLowerCase() === 'authorization'
    );
    if (token && !hasAuthHeader) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  let serializedBody: BodyInit | undefined;
  if (body !== undefined && body !== null) {
    if (typeof body === 'string') {
      serializedBody = body;
    } else {
      serializedBody = JSON.stringify(body);
      headers['Content-Type'] = 'application/json';
    }
  }

  let response: Response;
  try {
    response = await fetch(targetUrl, {
      ...customOptions,
      headers,
      body: serializedBody,
    });
  } catch (err: unknown) {
    const errorDetails = err instanceof Error ? err.message : 'Unknown network failure';
    throw new ApiError(
      `Unable to connect to the backend server (${errorDetails}). Please ensure the API is running at ${API_BASE_URL}.`,
      0,
      'Network Error'
    );
  }

  // Handle HTTP 204 No Content or responses with zero length
  if (response.status === 204 || response.headers.get('content-length') === '0') {
    if (!response.ok) {
      throw new ApiError(
        `Request failed with status ${response.status}`,
        response.status,
        response.statusText
      );
    }
    return undefined as T;
  }

  // Read response body text safely
  const responseText = await response.text();
  let parsedData: unknown = null;

  if (responseText.trim().length > 0) {
    try {
      parsedData = JSON.parse(responseText);
    } catch {
      parsedData = responseText;
    }
  }

  // Handle HTTP Error responses
  if (!response.ok) {
    // If receiving a 401 Unauthorized on a protected route, clear session and dispatch notification
    if (
      response.status === 401 &&
      !endpoint.includes('/token') &&
      !endpoint.includes('/auth/register') &&
      typeof window !== 'undefined'
    ) {
      localStorage.removeItem('support_portal_token');
      localStorage.removeItem('support_portal_user');
      window.dispatchEvent(new CustomEvent('auth:unauthorized'));
    }

    let errorMessage = `Request failed with status ${response.status}: ${response.statusText}`;
    let problemDetails: ProblemDetails | undefined;

    if (parsedData && typeof parsedData === 'object') {
      const dataObj = parsedData as Record<string, unknown>;

      // Check for RFC 7807 Problem Details or FastAPI error response
      if (typeof dataObj.detail === 'string') {
        errorMessage = dataObj.detail;
      } else if (Array.isArray(dataObj.detail) && dataObj.detail.length > 0) {
        // FastAPI validation error array
        errorMessage = dataObj.detail
          .map((item) => (typeof item === 'object' && item && 'msg' in item ? String(item.msg) : JSON.stringify(item)))
          .join('; ');
      } else if (typeof dataObj.title === 'string') {
        errorMessage = dataObj.title;
      }

      if (
        'title' in dataObj &&
        'status' in dataObj &&
        typeof dataObj.status === 'number'
      ) {
        problemDetails = {
          type: String(dataObj.type ?? 'about:blank'),
          title: String(dataObj.title),
          status: dataObj.status,
          detail: typeof dataObj.detail === 'string' ? dataObj.detail : errorMessage,
        };
      }
    }

    throw new ApiError(errorMessage, response.status, response.statusText, problemDetails);
  }

  return parsedData as T;
}

/**
 * Reusable HTTP method helpers.
 */
export const api = {
  get: <T>(
    endpoint: string,
    params?: Record<string, QueryParamValue>,
    options?: Omit<RequestOptions, 'params' | 'method'>
  ): Promise<T> =>
    apiRequest<T>(endpoint, { ...options, method: 'GET', params }),

  post: <T>(
    endpoint: string,
    body?: unknown,
    options?: Omit<RequestOptions, 'body' | 'method'>
  ): Promise<T> =>
    apiRequest<T>(endpoint, { ...options, method: 'POST', body }),

  patch: <T>(
    endpoint: string,
    body?: unknown,
    options?: Omit<RequestOptions, 'body' | 'method'>
  ): Promise<T> =>
    apiRequest<T>(endpoint, { ...options, method: 'PATCH', body }),

  delete: <T = void>(
    endpoint: string,
    options?: Omit<RequestOptions, 'method'>
  ): Promise<T> =>
    apiRequest<T>(endpoint, { ...options, method: 'DELETE' }),
};
