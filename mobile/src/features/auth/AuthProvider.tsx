import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { apiClient } from '@/services/api/instance';
import { getMe, type MeResponse } from '@/services/api';
import { supabase } from '@/services/supabase';
import { createAuthService, type AuthFailure } from './authService';

type AuthStatus = 'loading' | 'signedOut' | 'signedIn';

interface AuthContextValue {
  status: AuthStatus;
  me: MeResponse | null;
  /** Último motivo de fallo (para mostrar el mensaje en pantalla). */
  error: AuthFailure | null;
  signIn(email: string, password: string): Promise<boolean>;
  signOut(): Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const authService = createAuthService({ auth: supabase.auth, fetchMe: () => getMe(apiClient) });

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [me, setMe] = useState<MeResponse | null>(null);
  const [error, setError] = useState<AuthFailure | null>(null);

  useEffect(() => {
    let active = true;
    authService.restore().then((result) => {
      if (!active) return;
      if (result?.ok) {
        setMe(result.me);
        setStatus('signedIn');
      } else {
        setError(result ? result.reason : null);
        setStatus('signedOut');
      }
    });

    // Si la sesión se cierra desde otro lado (p. ej. el cliente HTTP tras un 401), se refleja aquí.
    const { data } = supabase.auth.onAuthStateChange((event) => {
      if (event === 'SIGNED_OUT') {
        setMe(null);
        setStatus('signedOut');
      }
    });
    return () => {
      active = false;
      data.subscription.unsubscribe();
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    setError(null);
    const result = await authService.signIn(email, password);
    if (result.ok) {
      setMe(result.me);
      setStatus('signedIn');
      return true;
    }
    setError(result.reason);
    return false;
  }, []);

  const signOut = useCallback(async () => {
    await authService.signOut();
    setMe(null);
    setStatus('signedOut');
  }, []);

  const value = useMemo(() => ({ status, me, error, signIn, signOut }), [status, me, error, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return context;
}
