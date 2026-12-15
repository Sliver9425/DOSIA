import type { ComponentType } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, View, type StyleProp, type ViewStyle } from 'react-native';

import { borderWidth, colors, iconSize, radius, spacing, touch } from '../theme';
import { AppText } from './AppText';

/**
 * Variantes del "Botón grande" de Figma:
 * - `primary` (Primario): fondo primario, texto blanco. Acción principal sobre fondo claro.
 * - `secondary` (Claro): fondo blanco, texto primario. Sobre fondo primario (Inicio)
 *   o, con `bordered`, como acción secundaria sobre fondo claro.
 * - `outline` (Contorno): borde blanco de 3 px y texto blanco. Solo sobre fondo primario.
 */
export type ButtonVariant = 'primary' | 'secondary' | 'outline';

type IconComponent = ComponentType<{ color?: string; size?: number }>;

export interface ButtonProps {
  label: string;
  onPress: () => void;
  variant?: ButtonVariant;
  /** Borde primario para el botón `secondary` sobre fondo claro (#F4F7F6 o blanco). */
  bordered?: boolean;
  /** Icono opcional a la izquierda (lucide-react-native). */
  icon?: IconComponent;
  disabled?: boolean;
  /** Muestra un indicador de carga y bloquea el botón. */
  loading?: boolean;
  /** Texto para el lector de pantalla si debe ser distinto de `label`. */
  accessibilityLabel?: string;
  accessibilityHint?: string;
  style?: StyleProp<ViewStyle>;
  testID?: string;
}

const palette: Record<ButtonVariant, { background: string; text: string; border: string }> = {
  primary: { background: colors.primary, text: colors.onPrimary, border: colors.primary },
  secondary: { background: colors.surface, text: colors.primary, border: colors.surface },
  outline: { background: 'transparent', text: colors.onPrimary, border: colors.onPrimary },
};

/**
 * Botón grande del Design System (DOS-44).
 * 80 dp de alto, radio 24, texto Atkinson Hyperlegible Bold 24 px.
 */
export function Button({
  label,
  onPress,
  variant = 'primary',
  bordered = false,
  icon: Icon,
  disabled = false,
  loading = false,
  accessibilityLabel,
  accessibilityHint,
  style,
  testID,
}: ButtonProps) {
  const c = palette[variant];
  const inactive = disabled || loading;
  const borderColor = variant === 'secondary' && bordered ? colors.primary : c.border;

  return (
    <Pressable
      testID={testID}
      onPress={onPress}
      disabled={inactive}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled: inactive, busy: loading }}
      style={({ pressed }) => [
        styles.base,
        { backgroundColor: c.background, borderColor },
        pressed && !inactive && styles.pressed,
        inactive && styles.inactive,
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={c.text} size="large" />
      ) : (
        <View style={styles.content}>
          {Icon ? <Icon color={c.text} size={iconSize.md} /> : null}
          <AppText variant="button" color={c.text} align="center">
            {label}
          </AppText>
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: touch.button,
    borderRadius: radius.lg,
    borderWidth: borderWidth.thick,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.xs,
    alignItems: 'center',
    justifyContent: 'center',
    alignSelf: 'stretch',
  },
  content: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: spacing.sm },
  // Superficies planas: el estado "presionado" se marca con opacidad, sin sombras.
  pressed: { opacity: 0.8 },
  inactive: { opacity: 0.45 },
});
