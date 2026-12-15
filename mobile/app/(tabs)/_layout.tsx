// Navegación principal (DOS-47): barra inferior de 3 pestañas — Hoy, Mi Pastillero y Preguntar.
// Este layout también protege las pestañas: sin sesión, redirige a /login.
import { Redirect } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { Mic, Pill, Sun } from 'lucide-react-native';
import type { ComponentType } from 'react';
import { ActivityIndicator, StyleSheet, View, type ColorValue } from 'react-native';

import { useAuth } from '@/features/auth/AuthProvider';
import { TabBar } from '@/ui/components';
import { colors } from '@/ui/theme';

type Icon = ComponentType<{ color?: string; size?: number }>;

function tabIcon(Icon: Icon) {
  return function TabIcon({ color, size }: { color: ColorValue; size: number }) {
    return <Icon color={typeof color === 'string' ? color : undefined} size={size} />;
  };
}

export default function TabsLayout() {
  const { status } = useAuth();

  if (status === 'signedOut') return <Redirect href="/login" />;
  if (status === 'loading') {
    return (
      <View style={styles.loading}>
        <ActivityIndicator size="large" color={colors.primary} accessibilityLabel="Cargando" />
      </View>
    );
  }

  return (
    <Tabs screenOptions={{ headerShown: false }} tabBar={(props) => <TabBar {...props} />}>
      <Tabs.Screen name="hoy" options={{ title: 'Hoy', tabBarIcon: tabIcon(Sun) }} />
      <Tabs.Screen
        name="pastillero"
        options={{ title: 'Pastillero', tabBarAccessibilityLabel: 'Mi Pastillero', tabBarIcon: tabIcon(Pill) }}
      />
      <Tabs.Screen name="ask" options={{ title: 'Preguntar', tabBarIcon: tabIcon(Mic) }} />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  loading: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.background },
});
