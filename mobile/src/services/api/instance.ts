import { env } from '@/config/env';
import { supabase } from '../supabase';
import { createApiClient } from './client';

/** Cliente único de la app, conectado a la sesión de Supabase. */
export const apiClient = createApiClient({
  baseUrl: env.apiUrl,
  session: {
    async getAccessToken() {
      const { data } = await supabase.auth.getSession();
      return data.session?.access_token ?? null;
    },
    async refresh() {
      const { data, error } = await supabase.auth.refreshSession();
      return error ? null : (data.session?.access_token ?? null);
    },
    async signOut() {
      await supabase.auth.signOut();
    },
  },
});
