import { ApiError, createApiClient, getMe, type SessionProvider } from '..';

const ME = { user_id: '6f1c1f5e-1d1a-4a51-9a64-0b2b6f1a1b11', email: 'ana@dosia.app', role: 'patient' };

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function makeSession(overrides: Partial<SessionProvider> = {}): jest.Mocked<SessionProvider> {
  return {
    getAccessToken: jest.fn().mockResolvedValue('token-1'),
    refresh: jest.fn().mockResolvedValue('token-2'),
    signOut: jest.fn().mockResolvedValue(undefined),
    ...overrides,
  } as jest.Mocked<SessionProvider>;
}

function setup(fetchFn: jest.Mock, session = makeSession()) {
  const client = createApiClient({ baseUrl: 'http://api.test/', session, fetchFn, timeoutMs: 10_000 });
  return { client, session };
}

async function catchError(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    return error as ApiError;
  }
  throw new Error('Se esperaba un error');
}

describe('cliente HTTP', () => {
  it('envía el token y devuelve /me tipado', async () => {
    const fetchFn = jest.fn().mockResolvedValue(jsonResponse(200, ME));
    const { client } = setup(fetchFn);

    await expect(getMe(client)).resolves.toEqual(ME);

    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe('http://api.test/api/v1/me');
    expect(init.headers.Authorization).toBe('Bearer token-1');
  });

  it('ante un 401 refresca una vez y repite la petición', async () => {
    const fetchFn = jest
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, {}))
      .mockResolvedValueOnce(jsonResponse(200, ME));
    const { client, session } = setup(fetchFn);

    await expect(getMe(client)).resolves.toEqual(ME);
    expect(session.refresh).toHaveBeenCalledTimes(1);
    expect(fetchFn.mock.calls[1][1].headers.Authorization).toBe('Bearer token-2');
    expect(session.signOut).not.toHaveBeenCalled();
  });

  it('si el 401 se repite cierra la sesión', async () => {
    const fetchFn = jest.fn().mockResolvedValue(jsonResponse(401, {}));
    const { client, session } = setup(fetchFn);

    const error = await catchError(getMe(client));
    expect(error.kind).toBe('unauthorized');
    expect(session.refresh).toHaveBeenCalledTimes(1);
    expect(session.signOut).toHaveBeenCalledTimes(1);
  });

  it('si no se puede refrescar cierra la sesión sin repetir', async () => {
    const fetchFn = jest.fn().mockResolvedValue(jsonResponse(401, {}));
    const { client, session } = setup(fetchFn, makeSession({ refresh: jest.fn().mockResolvedValue(null) }));

    expect((await catchError(getMe(client))).kind).toBe('unauthorized');
    expect(fetchFn).toHaveBeenCalledTimes(1);
    expect(session.signOut).toHaveBeenCalled();
  });

  it('traduce 403 y 5xx', async () => {
    const forbidden = setup(jest.fn().mockResolvedValue(jsonResponse(403, {})));
    expect((await catchError(getMe(forbidden.client))).kind).toBe('forbidden');

    const server = setup(jest.fn().mockResolvedValue(jsonResponse(503, {})));
    expect((await catchError(getMe(server.client))).kind).toBe('server');
  });

  it('sin red devuelve error de tipo network', async () => {
    const { client } = setup(jest.fn().mockRejectedValue(new TypeError('Network request failed')));
    expect((await catchError(getMe(client))).kind).toBe('network');
  });

  it('cancela la petición al superar el tiempo máximo', async () => {
    jest.useFakeTimers();
    try {
      const fetchFn = jest.fn(
        (_url: string, init: RequestInit) =>
          new Promise<Response>((_resolve, reject) => {
            init.signal?.addEventListener('abort', () => reject(new Error('aborted')));
          }),
      );
      const { client } = setup(fetchFn);

      const pending = catchError(getMe(client));
      await jest.advanceTimersByTimeAsync(10_000);
      expect((await pending).kind).toBe('timeout');
    } finally {
      jest.useRealTimers();
    }
  });

  it('rechaza respuestas que no cumplen el contrato', async () => {
    const { client } = setup(jest.fn().mockResolvedValue(jsonResponse(200, { ...ME, role: 'admin' })));
    expect((await catchError(getMe(client))).kind).toBe('invalid_response');
  });
});
