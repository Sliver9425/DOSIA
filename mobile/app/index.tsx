import { Redirect } from 'expo-router';
import { ActivityIndicator, View } from 'react-native';

import { useAuth } from '@/features/auth/AuthProvider';
import { palette } from '@/ui/palette';

export default function Index() {
  const { status } = useAuth();

  if (status === 'signedOut') return <Redirect href="/login" />;
  // Hasta que exista la navegación con pestañas (DOS-47), la sesión iniciada entra a Preguntar.
  if (status === 'signedIn') return <Redirect href="/ask" />;
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.background }}>
      <ActivityIndicator size="large" color={palette.primary} accessibilityLabel="Cargando" />
    </View>
  );
}
