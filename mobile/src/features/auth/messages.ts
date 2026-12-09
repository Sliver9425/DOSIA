import type { AuthFailure } from './authService';

// Frases cortas y en segunda persona, pensadas para adultos mayores.
export const authMessages: Record<AuthFailure | 'missing_fields', string> = {
  missing_fields: 'Escribe tu correo y tu contraseña.',
  invalid_credentials: 'Revisa tu correo y contraseña.',
  no_role: 'Tu cuenta aún no tiene acceso. Pide ayuda a tu cuidador/a.',
  network: 'No hay internet. Revisa tu conexión e inténtalo otra vez.',
  unknown: 'Algo salió mal. Inténtalo otra vez.',
};
