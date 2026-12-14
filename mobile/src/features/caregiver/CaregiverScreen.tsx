import { ChevronLeft, LogIn } from 'lucide-react-native';
import { Pressable, StyleSheet } from 'react-native';

import { AppText, Button, Card, ScreenContainer, ScreenHeader } from '@/ui/components';
import { colors, iconSize, spacing, touch } from '@/ui/theme';

export interface CaregiverScreenProps {
  /** true si la sesión iniciada tiene rol `caregiver` (lo resuelve la Auth de Dev 3). */
  isCaregiver: boolean;
  onBack: () => void;
  onSignIn: () => void;
}

/**
 * Flujo "Soy cuidador/a" — placeholder (DOS-49).
 * Punto de integración con la Auth de Dev 3: cuando exista el panel del cuidador,
 * se muestra aquí si `isCaregiver` es true.
 */
export function CaregiverScreen({ isCaregiver, onBack, onSignIn }: CaregiverScreenProps) {
  return (
    <ScreenContainer>
      <Pressable
        onPress={onBack}
        style={styles.back}
        accessibilityRole="button"
        accessibilityLabel="Volver al inicio"
        hitSlop={8}
      >
        <ChevronLeft color={colors.primary} size={iconSize.md} />
        <AppText variant="bodyBold" color={colors.primary}>
          Volver
        </AppText>
      </Pressable>

      <ScreenHeader title="Soy cuidador/a" />

      {isCaregiver ? (
        <Card>
          <AppText variant="bodyBold">Entraste como cuidador/a</AppText>
          <AppText color={colors.textSecondary}>
            Muy pronto verás aquí las tomas y avisos de las personas que cuidas.
          </AppText>
        </Card>
      ) : (
        <>
          <Card>
            <AppText variant="bodyBold">Acompaña a tu familiar</AppText>
            <AppText color={colors.textSecondary}>
              Con tu cuenta de cuidador/a podrás ver sus tomas y recibir avisos si algo no va bien.
            </AppText>
          </Card>
          <Button label="Entrar como cuidador/a" icon={LogIn} onPress={onSignIn} />
        </>
      )}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  back: {
    flexDirection: 'row',
    alignItems: 'center',
    alignSelf: 'flex-start',
    gap: spacing.xxs,
    minHeight: touch.min,
    paddingRight: spacing.sm,
  },
});
