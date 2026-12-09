import { Redirect } from 'expo-router';
import { ActivityIndicator, View } from 'react-native';

import { useAuth } from '@/features/auth/AuthProvider';
import { palette } from '@/ui/palette';

export default function Index() {
  const { status } = useAuth();

  if (status === 'signedOut') return <Redirect href="/login" />;
  // Temporal: con sesión iniciada aún no hay pantalla de destino.
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: palette.background }}>
      <ActivityIndicator size="large" color={palette.primary} accessibilityLabel="Cargando" />
    </View>
  );
}
