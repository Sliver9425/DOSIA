import { Redirect } from 'expo-router';
import { ActivityIndicator, View } from 'react-native';

import { useAuth } from '@/features/auth/AuthProvider';
import { colors } from '@/ui/theme';

// Stack Inicio → Tabs (DOS-47). La pantalla de bienvenida llega con DOS-48;
// mientras tanto, la sesión iniciada entra directo a las pestañas.
export default function Index() {
  const { status } = useAuth();

  if (status === 'signedOut') return <Redirect href="/login" />;
  if (status === 'signedIn') return <Redirect href="/hoy" />;
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background }}>
      <ActivityIndicator size="large" color={colors.primary} accessibilityLabel="Cargando" />
    </View>
  );
}
