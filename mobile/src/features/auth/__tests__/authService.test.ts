import { AuthApiError, AuthRetryableFetchError } from '@supabase/supabase-js';

import { ApiError, type MeResponse } from '../../../services/api';
import { createAuthService, type AuthClient } from '../authService';

const ME: MeResponse = { user_id: 'u-1', email: 'ana@dosia.app', role: 'patient' };

function setup({ signInError = null as unknown, session = null as unknown, fetchMe = jest.fn().mockResolvedValue(ME) } = {}) {
  const auth: jest.Mocked<AuthClient> = {
    signInWithPassword: jest.fn().mockResolvedValue({ error: signInError }),
    getSession: jest.fn().mockResolvedValue({ data: { session } }),
    signOut: jest.fn().mockResolvedValue({ error: null }),
  };
  return { auth, fetchMe, service: createAuthService({ auth, fetchMe }) };
}

describe('servicio de autenticación', () => {
  it('inicio correcto: entra y obtiene el rol desde /me', async () => {
    const { auth, service } = setup();

    await expect(service.signIn(' ana@dosia.app ', 'secreta')).resolves.toEqual({ ok: true, me: ME });
    expect(auth.signInWithPassword).toHaveBeenCalledWith({ email: 'ana@dosia.app', password: 'secreta' });
  });

  it('credenciales inválidas', async () => {
    const error = new AuthApiError('Invalid login credentials', 400, 'invalid_credentials');
    const { service, fetchMe } = setup({ signInError: error });

    await expect(service.signIn('ana@dosia.app', 'mal')).resolves.toEqual({ ok: false, reason: 'invalid_credentials' });
    expect(fetchMe).not.toHaveBeenCalled();
  });

  it('sin internet al iniciar sesión', async () => {
    const { service } = setup({ signInError: new AuthRetryableFetchError('Failed to fetch', 0) });
    await expect(service.signIn('ana@dosia.app', 'x')).resolves.toEqual({ ok: false, reason: 'network' });
  });

  it('sin rol (403): avisa y cierra la sesión', async () => {
    const fetchMe = jest.fn().mockRejectedValue(new ApiError('forbidden', 'Sin rol', 403));
    const { auth, service } = setup({ fetchMe });

    await expect(service.signIn('ana@dosia.app', 'x')).resolves.toEqual({ ok: false, reason: 'no_role' });
    expect(auth.signOut).toHaveBeenCalled();
  });

  it('restaura la sesión guardada sin pedir datos', async () => {
    const { auth, service } = setup({ session: { access_token: 't' } });

    await expect(service.restore()).resolves.toEqual({ ok: true, me: ME });
    expect(auth.signInWithPassword).not.toHaveBeenCalled();
  });

  it('sin sesión guardada devuelve null', async () => {
    const { service, fetchMe } = setup();
    await expect(service.restore()).resolves.toBeNull();
    expect(fetchMe).not.toHaveBeenCalled();
  });

  it('cierre de sesión', async () => {
    const { auth, service } = setup();
    await service.signOut();
    expect(auth.signOut).toHaveBeenCalled();
  });
});
