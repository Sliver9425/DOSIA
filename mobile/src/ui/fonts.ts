/**
 * Fuentes del Design System (DOS-42).
 * - Nunito ExtraBold (800) y Bold (700): títulos y logotipo.
 * - Atkinson Hyperlegible Regular (400) y Bold (700): cuerpo, botones y navegación.
 * Ambas son de Google Fonts con licencia SIL Open Font License.
 */
// Se importa cada peso por separado para no empaquetar los demás archivos de cada familia.
import { AtkinsonHyperlegible_400Regular } from '@expo-google-fonts/atkinson-hyperlegible/400Regular';
import { AtkinsonHyperlegible_700Bold } from '@expo-google-fonts/atkinson-hyperlegible/700Bold';
import { Nunito_700Bold } from '@expo-google-fonts/nunito/700Bold';
import { Nunito_800ExtraBold } from '@expo-google-fonts/nunito/800ExtraBold';

import { fontFamily } from './theme';

/** Mapa para `useFonts` (se carga una sola vez en `app/_layout.tsx`). */
export const fontAssets = {
  [fontFamily.headingExtraBold]: Nunito_800ExtraBold,
  [fontFamily.headingBold]: Nunito_700Bold,
  [fontFamily.body]: AtkinsonHyperlegible_400Regular,
  [fontFamily.bodyBold]: AtkinsonHyperlegible_700Bold,
};
