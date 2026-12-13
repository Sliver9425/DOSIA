// Placeholder de la pestaña Mi Pastillero (DOS-47). La implementa Dev 2 en la épica DOS-38.
import { AppText, Card, ScreenContainer, ScreenHeader } from '@/ui/components';
import { colors } from '@/ui/theme';

export default function PastilleroScreen() {
  return (
    <ScreenContainer>
      <ScreenHeader title="Mi Pastillero" />
      <Card>
        <AppText variant="bodyBold">Muy pronto</AppText>
        <AppText color={colors.textSecondary}>Aquí verás el estado de tu pastillero y su batería.</AppText>
      </Card>
    </ScreenContainer>
  );
}
