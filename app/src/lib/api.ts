/**
 * Talking to the SAKA FastAPI backend.
 *
 * Where is the backend? In order:
 *   1. EXPO_PUBLIC_API_URL in app/.env.local, if set (needed with `npx expo start --tunnel`).
 *   2. While developing: the same computer that runs Expo, port 8000
 *      (start the backend with: .venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000).
 */
import Constants from 'expo-constants';

import { supabase } from './supabase';

export function backendUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return fromEnv.replace(/\/$/, '');
  const expoHost = Constants.expoConfig?.hostUri?.split(':')[0];
  // In a browser (e.g. Safari on an iPhone), the backend is on the computer the page came from.
  const webHost = typeof window !== 'undefined' ? window.location?.hostname : undefined;
  return `http://${expoHost ?? webHost ?? 'localhost'}:8000`;
}

/** An error from the backend. `code` matches a key under "errors" in the translation files. */
export class ApiError extends Error {
  constructor(
    public code: string,
    public status: number,
    message: string,
    public details: Record<string, unknown> = {},
  ) {
    super(message);
  }
}

export function apiGet<T>(path: string): Promise<T> {
  return apiRequest<T>('GET', path);
}

export function apiPost<T>(path: string, body?: unknown): Promise<T> {
  return apiRequest<T>('POST', path, body);
}

export function apiPatch<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>('PATCH', path, body);
}

export function apiPut<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>('PUT', path, body);
}

export function apiDelete(path: string, body?: unknown): Promise<void> {
  return apiRequest<void>('DELETE', path, body);
}

async function apiRequest<T>(method: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE', path: string, body?: unknown): Promise<T> {
  const { data } = await supabase.auth.getSession();
  const token = data.session?.access_token;

  let response: Response;
  try {
    response = await fetch(`${backendUrl()}${path}`, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError('network', 0, 'Could not reach the SAKA backend.');
  }

  const json = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof json.detail === 'object' && json.detail ? json.detail : {};
    const { code = 'unknown', message = 'Something went wrong.', ...details } = detail;
    throw new ApiError(code, response.status, message, details);
  }
  return json as T;
}
