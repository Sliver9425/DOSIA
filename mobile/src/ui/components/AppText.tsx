import { Text, type TextProps } from 'react-native';

import { colors, typography, type TypographyVariant } from '../theme';

/** Tope de escalado: la letra crece con el ajuste del sistema sin romper el diseño. */
export const MAX_FONT_SCALE = 2;

const HEADER_VARIANTS: readonly TypographyVariant[] = ['title34', 'title32', 'title28'];

export interface AppTextProps extends TextProps {
  /** Estilo de texto de Figma. Por defecto `body` (Atkinson Hyperlegible 22 px). */
  variant?: TypographyVariant;
  /** Color del texto. Por defecto `colors.text`. */
  color?: string;
  align?: 'left' | 'center' | 'right';
}

/**
 * Texto del Design System (DOS-43).
 * - Variantes: títulos 34 / 32 / 28 (Nunito), cuerpo 22 y botón 24 (Atkinson Hyperlegible).
 * - Ninguna variante baja de 18 px.
 * - Respeta el tamaño de letra del sistema (hasta `MAX_FONT_SCALE`).
 * - Los títulos se anuncian como encabezado al lector de pantalla.
 */
export function AppText({ variant = 'body', color = colors.text, align, style, ...rest }: AppTextProps) {
  return (
    <Text
      accessibilityRole={HEADER_VARIANTS.includes(variant) ? 'header' : undefined}
      allowFontScaling
      maxFontSizeMultiplier={MAX_FONT_SCALE}
      {...rest}
      style={[typography[variant], { color }, align ? { textAlign: align } : null, style]}
    />
  );
}
