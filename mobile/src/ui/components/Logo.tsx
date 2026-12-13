import { useId } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { ClipPath, Defs, Path, Rect } from 'react-native-svg';

import { colors } from '../theme';

/**
 * Silueta del corazón en una caja de 100 × 100 (logo de Figma "Logo Dosia (corazón-cápsula)").
 * Se dibuja dos veces, recortada en mitades con una separación central de 6 px:
 * izquierda en primario (cuidado) y derecha en acento (medicamento).
 */
const HEART =
  'M50 19 C45 11 37 7 28 7.5 C15 8.5 6.5 18 6.5 31 C6.5 47 21 63 50 91 C79 63 93.5 47 93.5 31 ' +
  'C93.5 18 85 8.5 72 7.5 C63 7 55 11 50 19 Z';

/** El círculo blanco mide 1.68 veces el corazón (168 / 100 en Figma). */
const TILE_RATIO = 1.68;

export interface LogoProps {
  /** Lado del corazón en dp. Figma: 100 en Inicio, 52 en los encabezados. */
  size?: number;
  /**
   * Coloca el corazón sobre un círculo blanco. Úsalo sobre fondo primario (#0F6E6E),
   * donde la mitad izquierda no se vería.
   */
  withTile?: boolean;
  /** Texto para el lector de pantalla. Con `null` el logo es decorativo y se oculta. */
  accessibilityLabel?: string | null;
  testID?: string;
}

/** Logo de Dosia (DOS-46): corazón-cápsula con trazos planos en primario y acento. */
export function Logo({ size = 52, withTile = false, accessibilityLabel = 'Dosia', testID }: LogoProps) {
  const decorative = accessibilityLabel === null;
  // Ids únicos por instancia para que dos logos en la misma pantalla no compartan recortes.
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '');
  const left = `dosia-left-${uid}`;
  const right = `dosia-right-${uid}`;
  const heart = (
    <Svg width={size} height={size} viewBox="0 0 100 100">
      <Defs>
        <ClipPath id={left}>
          <Rect x="0" y="0" width="47" height="100" />
        </ClipPath>
        <ClipPath id={right}>
          <Rect x="53" y="0" width="47" height="100" />
        </ClipPath>
      </Defs>
      <Path d={HEART} fill={colors.primary} clipPath={`url(#${left})`} />
      <Path d={HEART} fill={colors.accent} clipPath={`url(#${right})`} />
    </Svg>
  );

  const tileSize = Math.round(size * TILE_RATIO);
  return (
    <View
      testID={testID}
      accessible={!decorative}
      accessibilityRole={decorative ? undefined : 'image'}
      accessibilityLabel={decorative ? undefined : accessibilityLabel}
      importantForAccessibility={decorative ? 'no-hide-descendants' : 'yes'}
      accessibilityElementsHidden={decorative}
      style={withTile ? [styles.tile, { width: tileSize, height: tileSize, borderRadius: tileSize / 2 }] : styles.plain}
    >
      {heart}
    </View>
  );
}

const styles = StyleSheet.create({
  plain: { alignItems: 'center', justifyContent: 'center' },
  tile: { backgroundColor: colors.surface, alignItems: 'center', justifyContent: 'center' },
});
