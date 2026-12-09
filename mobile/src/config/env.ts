// Expo solo inyecta las variables EXPO_PUBLIC_* cuando se leen de forma literal
// (process.env.EXPO_PUBLIC_X), por eso no se accede con una clave dinámica.

function required(name: string, value: string | undefined): string {
  if (!value) {
    throw new Error(`Falta la variable de entorno ${name}. Revisa mobile/.env (ver .env.example).`);
  }
  return value;
}

export const env = {
  get apiUrl(): string {
    return required('EXPO_PUBLIC_API_URL', process.env.EXPO_PUBLIC_API_URL).replace(/\/+$/, '');
  },
  get supabaseUrl(): string {
    return required('EXPO_PUBLIC_SUPABASE_URL', process.env.EXPO_PUBLIC_SUPABASE_URL);
  },
  get supabaseAnonKey(): string {
    return required('EXPO_PUBLIC_SUPABASE_ANON_KEY', process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY);
  },
  /** true mientras el endpoint del asistente (DOS-28) no exista en el backend. */
  get assistantMock(): boolean {
    return process.env.EXPO_PUBLIC_ASSISTANT_MOCK === 'true';
  },
};
