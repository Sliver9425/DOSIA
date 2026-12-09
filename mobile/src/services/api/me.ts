import type { ApiClient } from './client';

// Alineado con docs/openapi.json → components.schemas.MeResponse y Role
export type Role = 'patient' | 'caregiver';

export interface MeResponse {
  user_id: string;
  email: string | null;
  role: Role;
}

export function parseMe(data: unknown): MeResponse {
  const d = data as Partial<MeResponse> | null;
  if (
    !d ||
    typeof d.user_id !== 'string' ||
    !(d.email === null || typeof d.email === 'string') ||
    (d.role !== 'patient' && d.role !== 'caregiver')
  ) {
    throw new Error('MeResponse inválido');
  }
  return { user_id: d.user_id, email: d.email, role: d.role };
}

export function getMe(client: ApiClient, signal?: AbortSignal): Promise<MeResponse> {
  return client.request('/api/v1/me', { parse: parseMe, signal });
}
