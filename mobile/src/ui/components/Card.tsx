import type { ReactNode } from 'react';
import { StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { borderWidth, colors, radius, spacing } from '../theme';

export interface CardProps {
  children: ReactNode;
  /** Centra el contenido (p. ej. el estado "Todo está bien" del pastillero). */
  centered?: boolean;
  style?: StyleProp<ViewStyle>;
  /** Si se indica, la tarjeta se lee como un solo bloque con este texto. */
  accessibilityLabel?: string;
  testID?: string;
}

/**
 * Tarjeta del Design System (DOS-45): blanca, plana (sin sombras),
 * borde de 2 px #E3E9E7 y radio 24.
 */
export function Card({ children, centered = false, style, accessibilityLabel, testID }: CardProps) {
  return (
    <View
      testID={testID}
      accessible={accessibilityLabel ? true : undefined}
      accessibilityLabel={accessibilityLabel}
      style={[styles.card, centered && styles.centered, style]}
    >
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: colors.surface,
    borderColor: colors.border,
    borderWidth: borderWidth.thin,
    borderRadius: radius.lg,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.lg + 4,
    gap: spacing.md,
  },
  centered: { alignItems: 'center' },
});
