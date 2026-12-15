import { Bell } from 'lucide-react-native';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { AppText, Button, Card, Logo, ScreenContainer, ScreenHeader, StatusBanner } from '@/ui/components';
import { colors, radius, spacing, typography, type ColorToken, type TypographyVariant } from '@/ui/theme';

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.section}>
      <AppText variant="title28">{title}</AppText>
      {children}
    </View>
  );
}

const TYPOGRAPHY_SAMPLES: [TypographyVariant, string][] = [
  ['title34', 'Título 34 · Nunito ExtraBold'],
  ['title32', 'Título 32 · Nunito ExtraBold'],
  ['title28', 'Título 28 · Nunito Bold'],
  ['button', 'Botón 24 · Atkinson Bold'],
  ['body', 'Cuerpo 22 · Atkinson Regular'],
  ['bodyBold', 'Cuerpo 22 Bold · Atkinson Bold'],
  ['small', 'Navegación 18 · Atkinson Regular'],
  ['smallBold', 'Navegación 18 Bold · Atkinson Bold'],
];

/**
 * Vitrina interna del Design System (DOS-51). Solo existe en desarrollo:
 * muestra todos los tokens y componentes con sus variantes.
 */
export function DesignSystemShowcase({ onBack }: { onBack: () => void }) {
  const noop = () => {};

  return (
    <ScreenContainer>
      <ScreenHeader title="Design System" />
      <AppText color={colors.textSecondary}>Pantalla interna, solo visible en desarrollo.</AppText>
      <Button label="Volver" variant="secondary" bordered onPress={onBack} />

      <Section title="Colores">
        <View style={styles.swatches}>
          {(Object.keys(colors) as ColorToken[]).map((token) => (
            <View key={token} style={styles.swatchRow}>
              <View style={[styles.swatch, { backgroundColor: colors[token] }]} />
              <View style={styles.flex}>
                <AppText variant="smallBold">{token}</AppText>
                <AppText variant="small" color={colors.textSecondary}>
                  {colors[token]}
                </AppText>
              </View>
            </View>
          ))}
        </View>
      </Section>

      <Section title="Tipografía">
        {TYPOGRAPHY_SAMPLES.map(([variant, label]) => (
          <AppText key={variant} variant={variant}>
            {label} ({typography[variant].fontSize} px)
          </AppText>
        ))}
      </Section>

      <Section title="Botones">
        <Button label="Primario" onPress={noop} />
        <Button label="Secundario con borde" variant="secondary" bordered onPress={noop} />
        <Button label="Con icono" icon={Bell} onPress={noop} />
        <Button label="Cargando" loading onPress={noop} />
        <Button label="Deshabilitado" disabled onPress={noop} />
        <View style={styles.darkPanel}>
          <AppText variant="smallBold" color={colors.onPrimary}>
            Sobre fondo primario (Inicio)
          </AppText>
          <Button label="Claro" variant="secondary" onPress={noop} />
          <Button label="Contorno" variant="outline" onPress={noop} />
        </View>
      </Section>

      <Section title="Tarjeta">
        <Card>
          <AppText variant="bodyBold">Tarjeta</AppText>
          <AppText color={colors.textSecondary}>Blanca, plana, borde de 2 px y radio 24.</AppText>
        </Card>
      </Section>

      <Section title="Avisos">
        <StatusBanner
          tone="warning"
          message="No hay internet. No te preocupes: tus tomas se guardan y se envían solas a tu familia."
        />
        <StatusBanner
          tone="danger"
          title="Interacción peligrosa"
          message="Ibuprofeno y Losartán juntos pueden dañar tus riñones. Habla con tu médico."
        />
        <StatusBanner tone="success" message="Toma registrada" />
      </Section>

      <Section title="Logo">
        <View style={styles.logos}>
          <Logo size={52} />
          <Logo size={100} />
          <View style={styles.logoOnPrimary}>
            <Logo size={60} withTile />
          </View>
        </View>
      </Section>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  section: { gap: spacing.md, marginTop: spacing.lg },
  swatches: { gap: spacing.xs },
  swatchRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  swatch: { width: 48, height: 48, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  darkPanel: { backgroundColor: colors.primary, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.md },
  logos: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg, flexWrap: 'wrap' },
  logoOnPrimary: { backgroundColor: colors.primary, borderRadius: radius.lg, padding: spacing.md },
});
