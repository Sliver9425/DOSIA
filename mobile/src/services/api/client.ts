import { ApiError, errorFromStatus } from './errors';

export const DEFAULT_TIMEOUT_MS = 10_000;

/** Lo que el cliente necesita de la sesión. Lo implementa la capa de auth (Supabase). */
export interface SessionProvider {
  getAccessToken(): Promise<string | null>;
  /** Refresca la sesión y devuelve el nuevo token, o null si no se pudo. */
  refresh(): Promise<string | null>;
  signOut(): Promise<void>;
}

/** Valida el JSON recibido y lo convierte al tipo esperado; lanza si no cumple el contrato. */
export type Parser<T> = (data: unknown) => T;

export interface RequestOptions<T> {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  parse: Parser<T>;
  signal?: AbortSignal;
  /** false para endpoints públicos (sin Authorization). */
  auth?: boolean;
}

export interface ApiClientConfig {
  baseUrl: string;
  session: SessionProvider;
  timeoutMs?: number;
  fetchFn?: typeof fetch;
}

export interface ApiClient {
  request<T>(path: string, options: RequestOptions<T>): Promise<T>;
}

export function createApiClient(config: ApiClientConfig): ApiClient {
  const baseUrl = config.baseUrl.replace(/\/+$/, '');
  const timeoutMs = config.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const fetchFn = config.fetchFn ?? ((...args: Parameters<typeof fetch>) => fetch(...args));

  async function send<T>(path: string, options: RequestOptions<T>, token: string | null) {
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const onExternalAbort = () => controller.abort();
    if (options.signal?.aborted) controller.abort();
    options.signal?.addEventListener('abort', onExternalAbort);

    const headers: Record<string, string> = { Accept: 'application/json' };
    if (options.body !== undefined) headers['Content-Type'] = 'application/json';
    if (token) headers.Authorization = `Bearer ${token}`;

    try {
      return await fetchFn(`${baseUrl}${path}`, {
        method: options.method ?? 'GET',
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        signal: controller.signal,
      });
    } catch {
      if (timedOut) throw new ApiError('timeout', 'Tiempo agotado');
      if (options.signal?.aborted) throw new ApiError('cancelled', 'Petición cancelada');
      throw new ApiError('network', 'Sin conexión con el servidor');
    } finally {
      clearTimeout(timer);
      options.signal?.removeEventListener('abort', onExternalAbort);
    }
  }

  async function parseBody<T>(response: Response, parse: Parser<T>): Promise<T> {
    let data: unknown = null;
    if (response.status !== 204) {
      try {
        data = await response.json();
      } catch {
        throw new ApiError('invalid_response', 'La respuesta no es JSON válido', response.status);
      }
    }
    try {
      return parse(data);
    } catch {
      throw new ApiError('invalid_response', 'La respuesta no cumple el contrato', response.status);
    }
  }

  return {
    async request<T>(path: string, options: RequestOptions<T>): Promise<T> {
      const useAuth = options.auth ?? true;
      const token = useAuth ? await config.session.getAccessToken() : null;
      let response = await send(path, options, token);

      // Ante un 401 se refresca la sesión una sola vez y se repite la petición.
      if (response.status === 401 && useAuth) {
        const refreshed = await config.session.refresh();
        if (refreshed) response = await send(path, options, refreshed);
        if (!refreshed || response.status === 401) {
          await config.session.signOut();
          throw errorFromStatus(401);
        }
      }

      if (!response.ok) throw errorFromStatus(response.status);
      return parseBody(response, options.parse);
    },
  };
}
