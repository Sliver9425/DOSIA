// Placeholder de la pestaña Hoy (DOS-47). La implementa Dev 2 en la épica DOS-38.
import { AppText, Card, ScreenContainer, ScreenHeader } from '@/ui/components';
import { colors } from '@/ui/theme';

export default function HoyScreen() {
  return (
    <ScreenContainer>
      <ScreenHeader title="Hoy" />
      <Card>
        <AppText variant="bodyBold">Muy pronto</AppText>
        <AppText color={colors.textSecondary}>Aquí verás tu toma actual y podrás marcarla como tomada.</AppText>
      </Card>
    </ScreenContainer>
  );
}
