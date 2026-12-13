import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { spacing } from '../theme';
import { AppText } from './AppText';
import { Logo } from './Logo';

export interface ScreenHeaderProps {
  title: string;
  /** Acción opcional a la derecha (p. ej. cerrar sesión). */
  right?: ReactNode;
}

/** Encabezado de las pantallas con pestañas (Figma "Encabezado"): logo de 52 px + título 32. */
export function ScreenHeader({ title, right }: ScreenHeaderProps) {
  return (
    <View style={styles.row}>
      <Logo size={52} accessibilityLabel={null} />
      <AppText variant="title32" style={styles.title}>
        {title}
      </AppText>
      {right}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm + 2 },
  title: { flex: 1 },
});
