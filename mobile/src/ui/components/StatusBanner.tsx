import { Check, TriangleAlert, WifiOff } from 'lucide-react-native';
import type { ComponentType, ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { borderWidth, colors, iconSize, radius, spacing } from '../theme';
import { AppText } from './AppText';

/**
 * - `warning` (ámbar): "atención tranquila", p. ej. sin internet. Nunca es un error.
 * - `danger` (rojo): SOLO peligro real (interacción peligrosa, dosis omitida).
 * - `success` (verde): confirmaciones, p. ej. "Toma registrada".
 */
export type StatusTone = 'warning' | 'danger' | 'success';

type IconComponent = ComponentType<{ color?: string; size?: number }>;

const tones: Record<
  StatusTone,
  { background: string; border: string; borderWidth: number; text: string; icon: string; Icon: IconComponent }
> = {
  warning: {
    background: colors.warningBackground,
    border: colors.accent,
    borderWidth: borderWidth.thin,
    text: colors.warningText,
    icon: colors.accentText,
    Icon: WifiOff,
  },
  danger: {
    background: colors.dangerBackground,
    border: colors.danger,
    borderWidth: borderWidth.thick,
    text: colors.dangerText,
    icon: colors.dangerIcon,
    Icon: TriangleAlert,
  },
  success: {
    background: colors.primarySoft,
    border: colors.primary,
    borderWidth: borderWidth.thin,
    text: colors.text,
    icon: colors.primary,
    Icon: Check,
  },
};

export interface StatusBannerProps {
  tone: StatusTone;
  /** Texto principal (obligatorio: el estado nunca depende solo del color). */
  message: string;
  /** Título en negrita sobre el mensaje (p. ej. "Interacción peligrosa"). */
  title?: string;
  /** Otro icono de lucide-react-native en lugar del de cada tono. */
  icon?: IconComponent;
  /** Contenido extra debajo del mensaje (p. ej. un enlace "Deshacer" o "Escuchar"). */
  children?: ReactNode;
  testID?: string;
}

/**
 * Aviso de estado (DOS-45). Siempre icono + texto.
 * Los tonos `warning` y `danger` se anuncian solos al lector de pantalla.
 */
export function StatusBanner({ tone, message, title, icon, children, testID }: StatusBannerProps) {
  const t = tones[tone];
  const Icon = icon ?? t.Icon;
  const urgent = tone !== 'success';

  return (
    <View
      testID={testID}
      // Sin contenido interactivo, el aviso se lee como un solo bloque (icono + título + mensaje).
      accessible={children ? undefined : true}
      accessibilityRole={urgent ? 'alert' : undefined}
      accessibilityLiveRegion={tone === 'danger' ? 'assertive' : 'polite'}
      style={[
        styles.box,
        tone === 'danger' && styles.boxDanger,
        { backgroundColor: t.background, borderColor: t.border, borderWidth: t.borderWidth },
      ]}
    >
      {title ? (
        <>
          <View style={styles.row}>
            <Icon color={t.icon} size={iconSize.lg} />
            <AppText variant="bodyBold" color={t.text} style={styles.flex}>
              {title}
            </AppText>
          </View>
          <AppText color={t.text}>{message}</AppText>
        </>
      ) : (
        <View style={[styles.row, styles.rowTop]}>
          <Icon color={t.icon} size={iconSize.md} />
          <AppText color={t.text} style={styles.flex}>
            {message}
          </AppText>
        </View>
      )}
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { borderRadius: radius.md, padding: spacing.md + 4, gap: spacing.xs },
  boxDanger: { borderRadius: radius.lg, paddingVertical: spacing.md + 2 },
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm + 2 },
  rowTop: { alignItems: 'flex-start' },
  flex: { flex: 1 },
});
