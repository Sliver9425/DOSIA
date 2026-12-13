import type { ReactElement, ReactNode } from 'react';
import { ScrollView, StyleSheet, View, type RefreshControlProps, type StyleProp, type ViewStyle } from 'react-native';
import { SafeAreaView, type Edge } from 'react-native-safe-area-context';

import { colors, spacing } from '../theme';

export interface ScreenContainerProps {
  children: ReactNode;
  /** Contenido con scroll (por defecto). Con `false` el contenido ocupa la pantalla fija. */
  scroll?: boolean;
  /** Color de fondo. Por defecto `colors.background` (#F4F7F6). Inicio usa `colors.primary`. */
  backgroundColor?: string;
  /** Bordes protegidos por la safe area. Dentro de pestañas el inferior lo maneja la barra. */
  edges?: Edge[];
  /** "Deslizar para actualizar" (solo con scroll). */
  refreshControl?: ReactElement<RefreshControlProps>;
  /** Estilo extra para el contenido (p. ej. otro espaciado). */
  contentStyle?: StyleProp<ViewStyle>;
  testID?: string;
}

/**
 * Contenedor base de todas las pantallas (DOS-43): fondo, márgenes seguros
 * (notch, barra de estado) y margen lateral de 24 px.
 */
export function ScreenContainer({
  children,
  scroll = true,
  backgroundColor = colors.background,
  edges = ['top', 'left', 'right'],
  refreshControl,
  contentStyle,
  testID,
}: ScreenContainerProps) {
  return (
    <SafeAreaView style={[styles.safe, { backgroundColor }]} edges={edges} testID={testID}>
      {scroll ? (
        <ScrollView
          contentContainerStyle={[styles.content, contentStyle]}
          keyboardShouldPersistTaps="handled"
          refreshControl={refreshControl}
        >
          {children}
        </ScrollView>
      ) : (
        <View style={[styles.content, styles.fill, contentStyle]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  content: {
    flexGrow: 1,
    paddingHorizontal: spacing.lg,
    paddingTop: spacing.lg,
    paddingBottom: spacing.md,
    gap: spacing.md,
  },
  fill: { flex: 1 },
});
