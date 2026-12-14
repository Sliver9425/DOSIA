import { useRouter } from 'expo-router';

import { useAuth } from '@/features/auth/AuthProvider';
import { CaregiverScreen } from '@/features/caregiver/CaregiverScreen';

// Ruta "Soy cuidador/a" (DOS-49). Lista para integrar la Auth de Dev 3 (rol `caregiver`).
export default function CuidadorRoute() {
  const router = useRouter();
  const { me } = useAuth();

  return (
    <CaregiverScreen
      isCaregiver={me?.role === 'caregiver'}
      onBack={() => (router.canGoBack() ? router.back() : router.replace('/'))}
      onSignIn={() => router.push('/login')}
    />
  );
}
