import { Redirect, useRouter } from 'expo-router';

import { DesignSystemShowcase } from '@/features/dev/DesignSystemShowcase';

// Vitrina del Design System (DOS-51). En la app publicada esta ruta redirige a Inicio.
export default function DesignSystemRoute() {
  const router = useRouter();
  if (!__DEV__) return <Redirect href="/" />;
  return <DesignSystemShowcase onBack={() => (router.canGoBack() ? router.back() : router.replace('/'))} />;
}
