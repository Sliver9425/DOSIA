export type ApiErrorKind =
  | 'network' // sin internet o el servidor no responde
  | 'timeout' // se superó el tiempo máximo de la petición
  | 'cancelled' // la pantalla canceló la petición
  | 'unauthorized' // 401: sesión vencida
  | 'forbidden' // 403: sin permiso o sin rol
  | 'bad_request' // otros 4xx
  | 'server' // 5xx
  | 'invalid_response'; // la respuesta no cumple el contrato

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function errorFromStatus(status: number): ApiError {
  if (status === 401) return new ApiError('unauthorized', 'La sesión venció', status);
  if (status === 403) return new ApiError('forbidden', 'Sin permiso para esta acción', status);
  if (status >= 500) return new ApiError('server', 'Error del servidor', status);
  return new ApiError('bad_request', `Petición rechazada (${status})`, status);
}
