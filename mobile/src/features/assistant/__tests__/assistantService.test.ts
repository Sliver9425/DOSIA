import { ApiError, type ApiClient } from '../../../services/api';
import { AskError, createAssistantService, parseAskResponse, type AskFailure } from '../assistantService';

function clientReturning(result: () => Promise<unknown>) {
  const request = jest.fn((_path: string, options: { parse: (d: unknown) => unknown }) =>
    result().then((data) => options.parse(data)),
  );
  return { client: { request } as unknown as ApiClient, request };
}

async function failure(promise: Promise<unknown>): Promise<AskFailure> {
  try {
    await promise;
  } catch (error) {
    return (error as AskError).reason;
  }
  throw new Error('Se esperaba un error');
}

describe('servicio del asistente', () => {
  it('respuesta normal', async () => {
    const answer = { answer_text: 'Tómala con agua.', is_danger_alert: false, provider_used: 'groq' };
    const { client, request } = clientReturning(async () => answer);

    await expect(createAssistantService(client).ask('  ¿Cómo tomo mi pastilla?  ')).resolves.toEqual(answer);
    expect(request).toHaveBeenCalledWith(
      '/api/v1/assistant/ask',
      expect.objectContaining({ method: 'POST', body: { question: '¿Cómo tomo mi pastilla?' } }),
    );
  });

  it('respuesta con alerta de interacción', async () => {
    const answer = { answer_text: 'No los combines.', is_danger_alert: true, provider_used: 'ollama' };
    const { client } = clientReturning(async () => answer);

    const result = await createAssistantService(client).ask('¿Puedo tomar ibuprofeno?');
    expect(result.is_danger_alert).toBe(true);
  });

  it('contrato inválido', () => {
    expect(() => parseAskResponse({ answer_text: 'hola' })).toThrow();
    expect(() => parseAskResponse({ answer_text: '', is_danger_alert: false, provider_used: 'groq' })).toThrow();
  });

  it('traduce el contrato inválido del cliente HTTP', async () => {
    const { client } = clientReturning(async () => {
      throw new ApiError('invalid_response', 'x', 200);
    });
    expect(await failure(createAssistantService(client).ask('hola'))).toBe('invalid_response');
  });

  it('sin internet', async () => {
    const { client } = clientReturning(async () => {
      throw new ApiError('network', 'x');
    });
    expect(await failure(createAssistantService(client).ask('hola'))).toBe('network');
  });

  it('rechaza preguntas vacías o de más de 500 caracteres sin enviarlas', async () => {
    const { client, request } = clientReturning(async () => ({}));
    const service = createAssistantService(client);

    expect(await failure(service.ask('   '))).toBe('empty');
    expect(await failure(service.ask('a'.repeat(501)))).toBe('too_long');
    expect(request).not.toHaveBeenCalled();
  });
});
