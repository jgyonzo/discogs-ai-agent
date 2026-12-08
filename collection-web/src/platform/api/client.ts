// The only place the app talks to the backend. Paths are constrained to the
// published API description, so a route that does not exist is a type error.
import type { paths } from './schema';

export type ApiPath = keyof paths & string;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly extra: Record<string, unknown>;

  constructor(status: number, code: string, extra: Record<string, unknown> = {}) {
    super(code);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.extra = extra;
  }
}

/** The request never reached the server (offline, server down). */
export class NetworkError extends Error {
  constructor() {
    super('network');
    this.name = 'NetworkError';
  }
}

export function isAbort(error: unknown): boolean {
  return error instanceof DOMException
    ? error.name === 'AbortError'
    : (error as { name?: string } | null)?.name === 'AbortError';
}

export type Query = Record<string, string | number | boolean | undefined>;

interface Options {
  query?: Query;
  json?: unknown;
  form?: FormData;
  signal?: AbortSignal;
}

function address(path: string, query?: Query): string {
  const url = new URL(path, window.location.origin);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined) url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function request<T>(method: 'GET' | 'POST', path: ApiPath, options: Options = {}): Promise<T> {
  const init: RequestInit = { method, signal: options.signal };
  if (options.form) {
    init.body = options.form;
  } else if (options.json !== undefined) {
    init.body = JSON.stringify(options.json);
    init.headers = { 'Content-Type': 'application/json' };
  }
  let response: Response;
  try {
    response = await fetch(address(path, options.query), init);
  } catch (error) {
    if (isAbort(error)) throw error;
    throw new NetworkError();
  }
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) {
    const envelope = (body as { error?: Record<string, unknown> } | null)?.error;
    const code = typeof envelope?.code === 'string' ? envelope.code : 'unknown';
    // `message` is diagnostic English text: deliberately not carried along.
    const { code: _c, message: _m, ...extra } = envelope ?? {};
    throw new ApiError(response.status, code, extra);
  }
  return body as T;
}

export const api = {
  get: <T>(path: ApiPath, query?: Query, signal?: AbortSignal) =>
    request<T>('GET', path, { query, signal }),
  post: <T>(path: ApiPath, json: unknown = {}, signal?: AbortSignal) =>
    request<T>('POST', path, { json, signal }),
  upload: <T>(path: ApiPath, form: FormData, signal?: AbortSignal) =>
    request<T>('POST', path, { form, signal }),
};
