import { isApiError, type ApiClient } from '../../services/api';

export const MAX_QUESTION_LENGTH = 500;

// Contrato propuesto: POST /api/v1/assistant/ask (a confirmar con DOS-28)
export interface AskRequest {
  question: string;
}

export interface AskResponse {
  answer_text: string;
  is_danger_alert: boolean;
  provider_used: string;
}

export type AskFailure =
  | 'empty'
  | 'too_long'
  | 'network'
  | 'timeout'
  | 'session'
  | 'server'
  | 'invalid_response'
  | 'cancelled';

export class AskError extends Error {
  constructor(readonly reason: AskFailure) {
    super(reason);
    this.name = 'AskError';
  }
}

export interface AssistantService {
  ask(question: string, signal?: AbortSignal): Promise<AskResponse>;
}

export function parseAskResponse(data: unknown): AskResponse {
  const d = data as Partial<AskResponse> | null;
  if (
    !d ||
    typeof d.answer_text !== 'string' ||
    d.answer_text.trim() === '' ||
    typeof d.is_danger_alert !== 'boolean' ||
    typeof d.provider_used !== 'string'
  ) {
    throw new Error('AskResponse inválido');
  }
  return { answer_text: d.answer_text, is_danger_alert: d.is_danger_alert, provider_used: d.provider_used };
}

/** Rechaza la pregunta antes de enviarla si está vacía o es demasiado larga. */
export function validateQuestion(question: string): string {
  const trimmed = question.trim();
  if (!trimmed) throw new AskError('empty');
  if (trimmed.length > MAX_QUESTION_LENGTH) throw new AskError('too_long');
  return trimmed;
}

function toAskError(error: unknown): AskError {
  if (error instanceof AskError) return error;
  if (isApiError(error)) {
    switch (error.kind) {
      case 'network':
      case 'timeout':
      case 'cancelled':
      case 'invalid_response':
        return new AskError(error.kind);
      case 'unauthorized':
      case 'forbidden':
        return new AskError('session');
      default:
        return new AskError('server');
    }
  }
  return new AskError('server');
}

export function createAssistantService(client: ApiClient): AssistantService {
  return {
    async ask(question, signal) {
      const body: AskRequest = { question: validateQuestion(question) };
      try {
        return await client.request('/api/v1/assistant/ask', {
          method: 'POST',
          body,
          parse: parseAskResponse,
          signal,
        });
      } catch (error) {
        throw toAskError(error);
      }
    },
  };
}

/** Respuestas simuladas mientras el backend no tenga el endpoint (EXPO_PUBLIC_ASSISTANT_MOCK=true). */
export function createMockAssistantService(delayMs = 800): AssistantService {
  return {
    async ask(question, signal) {
      const q = validateQuestion(question).toLowerCase();
      await new Promise<void>((resolve, reject) => {
        const timer = setTimeout(resolve, delayMs);
        signal?.addEventListener('abort', () => {
          clearTimeout(timer);
          reject(new AskError('cancelled'));
        });
      });
      if (q.includes('ibuprofeno')) {
        return {
          answer_text:
            'No tomes ibuprofeno junto con tu anticoagulante: aumenta el riesgo de sangrado. Consulta a tu médico antes.',
          is_danger_alert: true,
          provider_used: 'mock',
        };
      }
      if (q.includes('olvid')) {
        return {
          answer_text:
            'Si te olvidaste una toma, tómala apenas lo recuerdes. Si ya casi es la hora de la siguiente, sáltala y no tomes doble.',
          is_danger_alert: false,
          provider_used: 'mock',
        };
      }
      return {
        answer_text: 'Esta es una respuesta de prueba. El asistente real aún no está conectado.',
        is_danger_alert: false,
        provider_used: 'mock',
      };
    },
  };
}
