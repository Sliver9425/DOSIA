import { Redirect, useRouter } from 'expo-router';

import { useAuth } from '@/features/auth/AuthProvider';
import { WelcomeScreen } from '@/features/welcome/WelcomeScreen';

// Inicio (DOS-48). Stack Inicio → Tabs: con la sesión ya iniciada se entra directo a las pestañas.
export default function Index() {
  const router = useRouter();
  const { status } = useAuth();

  if (status === 'signedIn') return <Redirect href="/hoy" />;

  // "Comenzar" abre las pestañas; si no hay sesión, su layout lleva primero a /login.
  return (
    <WelcomeScreen
      onStart={() => router.push('/hoy')}
      onCaregiver={() => router.push('/cuidador')}
      onOpenDesignSystem={__DEV__ ? () => router.push('/dev/design-system') : undefined}
    />
  );
}
