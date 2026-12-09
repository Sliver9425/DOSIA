import type { AskFailure } from './assistantService';

export const QUICK_QUESTIONS = [
  '¿Puedo tomar ibuprofeno?',
  '¿Qué hago si me olvidé?',
  '¿Para qué sirve mi pastilla?',
] as const;

export const voiceMessages = {
  unavailable: 'La voz no está disponible en este teléfono. Escribe tu pregunta abajo.',
  denied: 'Para preguntar con la voz, permite el uso del micrófono. Mientras tanto, escribe tu pregunta abajo.',
  error: 'No te escuchamos bien. Toca el micrófono otra vez o escribe tu pregunta.',
} as const;

export const askMessages: Record<AskFailure, string> = {
  empty: 'Escribe o di tu pregunta.',
  too_long: 'Tu pregunta es muy larga. Hazla más corta.',
  network: 'No hay internet. Revisa tu conexión e inténtalo otra vez.',
  timeout: 'El asistente tardó mucho en responder. Inténtalo otra vez.',
  session: 'Tu sesión terminó. Vuelve a entrar.',
  server: 'El asistente no está disponible ahora. Inténtalo más tarde.',
  invalid_response: 'No pudimos leer la respuesta. Inténtalo otra vez.',
  cancelled: 'Se canceló la pregunta.',
};
