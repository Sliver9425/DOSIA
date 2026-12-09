import { isAuthApiError, isAuthRetryableFetchError } from '@supabase/supabase-js';

import { isApiError, type MeResponse } from '../../services/api';

export type AuthFailure =
  | 'invalid_credentials' // correo o contraseña incorrectos
  | 'no_role' // el backend respondió 403: el usuario no tiene rol patient/caregiver
  | 'network' // sin internet o servidor caído
  | 'unknown';

export type AuthResult = { ok: true; me: MeResponse } | { ok: false; reason: AuthFailure };

/** Lo mínimo que se usa de supabase.auth (facilita las pruebas). */
export interface AuthClient {
  signInWithPassword(credentials: { email: string; password: string }): Promise<{ error: unknown }>;
  getSession(): Promise<{ data: { session: unknown | null } }>;
  signOut(): Promise<unknown>;
}

export interface AuthDeps {
  auth: AuthClient;
  fetchMe: () => Promise<MeResponse>;
}

function toFailure(error: unknown): AuthFailure {
  if (isApiError(error)) {
    if (error.kind === 'forbidden') return 'no_role';
    if (error.kind === 'network' || error.kind === 'timeout') return 'network';
    return 'unknown';
  }
  if (isAuthRetryableFetchError(error)) return 'network';
  if (isAuthApiError(error) && (error.code === 'invalid_credentials' || error.status === 400)) {
    return 'invalid_credentials';
  }
  return 'unknown';
}

export function createAuthService({ auth, fetchMe }: AuthDeps) {
  /** Consulta /me para conocer el rol; si no tiene rol se cierra la sesión de Supabase. */
  async function loadProfile(): Promise<AuthResult> {
    try {
      return { ok: true, me: await fetchMe() };
    } catch (error) {
      const reason = toFailure(error);
      if (reason === 'no_role') await auth.signOut();
      return { ok: false, reason };
    }
  }

  return {
    async signIn(email: string, password: string): Promise<AuthResult> {
      const { error } = await auth.signInWithPassword({ email: email.trim(), password });
      if (error) return { ok: false, reason: toFailure(error) };
      return loadProfile();
    },

    /** Restaura la sesión guardada al abrir la app. null = no había sesión. */
    async restore(): Promise<AuthResult | null> {
      const { data } = await auth.getSession();
      if (!data.session) return null;
      return loadProfile();
    },

    async signOut(): Promise<void> {
      await auth.signOut();
    },
  };
}

export type AuthService = ReturnType<typeof createAuthService>;
