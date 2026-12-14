import { StatusBar } from 'expo-status-bar';
import { StyleSheet, View } from 'react-native';

import { AppText, Button, Logo, ScreenContainer } from '@/ui/components';
import { colors, spacing } from '@/ui/theme';

export const WELCOME_PHRASE = 'Tu tratamiento sigue, aunque se vaya la luz.';

export interface WelcomeScreenProps {
  /** "Comenzar": entra a las pestañas. */
  onStart: () => void;
  /** "Soy cuidador/a". Sin esta función el botón aparece deshabilitado. */
  onCaregiver?: () => void;
}

/**
 * Pantalla de Inicio / bienvenida (DOS-48), según el marco "1 · Inicio" de Figma:
 * fondo primario, logo en círculo blanco, logotipo, frase y dos botones grandes.
 */
export function WelcomeScreen({ onStart, onCaregiver }: WelcomeScreenProps) {
  return (
    <ScreenContainer
      backgroundColor={colors.primary}
      edges={['top', 'bottom', 'left', 'right']}
      contentStyle={styles.content}
    >
      <StatusBar style="light" />

      <View style={styles.hero}>
        <Logo size={100} withTile accessibilityLabel={null} />
        <AppText variant="title34" color={colors.onPrimary} align="center">
          Dosia
        </AppText>
        <AppText variant="title28" color={colors.onPrimary} align="center" accessibilityRole="text">
          {WELCOME_PHRASE}
        </AppText>
      </View>

      <View style={styles.actions}>
        <Button label="Comenzar" variant="secondary" onPress={onStart} accessibilityHint="Abre tus tomas de hoy" />
        <Button
          label="Soy cuidador/a"
          variant="outline"
          onPress={onCaregiver ?? (() => {})}
          disabled={!onCaregiver}
          accessibilityHint={onCaregiver ? 'Abre el acceso para cuidadores' : 'Disponible pronto'}
        />
      </View>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  content: { paddingTop: spacing.xxl, paddingBottom: spacing.xl, gap: spacing.xl },
  hero: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: spacing.md + 4 },
  actions: { gap: spacing.md },
});
