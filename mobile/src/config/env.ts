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
};
