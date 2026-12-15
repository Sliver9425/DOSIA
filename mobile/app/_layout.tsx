import { useFonts } from 'expo-font';
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';

import { AuthProvider } from '@/features/auth/AuthProvider';
import { fontAssets } from '@/ui/fonts';

// La pantalla de carga se mantiene visible hasta que las fuentes estén listas (DOS-42).
SplashScreen.preventAutoHideAsync().catch(() => {
  // En recargas rápidas puede que ya esté oculta: no es un error.
});

export default function RootLayout() {
  const [fontsLoaded, fontError] = useFonts(fontAssets);
  const ready = fontsLoaded || fontError !== null;

  useEffect(() => {
    // Si una fuente falla, la app sigue con la fuente del sistema en lugar de quedarse en la carga.
    if (ready) SplashScreen.hideAsync().catch(() => {});
  }, [ready]);

  if (!ready) return null;

  return (
    <AuthProvider>
      {/* Barra de estado oscura sobre fondo claro; Inicio la cambia a clara sobre el primario. */}
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerShown: false }} />
    </AuthProvider>
  );
}
