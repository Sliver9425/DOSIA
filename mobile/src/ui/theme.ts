/**
 * Design System de Dosia — tokens (DOS-41).
 *
 * Fuente única de colores, tamaños de texto, espaciados, radios y bordes.
 * Los valores salen de la línea gráfica documentada en Figma (DOS-52, DOS-53):
 * el nombre de la variable de Figma va en el comentario de cada color.
 *
 * Reglas de uso:
 * - Rojo (`danger`) solo para peligro real: interacciones peligrosas y dosis omitidas.
 * - Ámbar (`accent`) es "atención tranquila" (toma actual, sin internet), nunca error.
 * - El estado nunca depende solo del color: siempre va con icono + texto.
 * - Superficies planas: sin degradados ni sombras fuertes.
 */

/** Colores principales y de apoyo. */
export const colors = {
  // --- Principales (5) ---
  /** `primario`: botones principales, isotipo, pestaña activa, fondo de Inicio. */
  primary: '#0F6E6E',
  /** `texto`: títulos y cuerpo. */
  text: '#16263A',
  /** `acento`: toma actual, aviso sin internet, mitad derecha de la cápsula. Decorativo: no usar como color de texto. */
  accent: '#F2A541',
  /**
   * `alerta`: solo interacciones peligrosas y dosis omitidas.
   * Para bordes e iconos. No usar como color de texto (4.38:1 sobre blanco): el texto va en `dangerText`.
   */
  danger: '#D64545',
  /** `fondo`: fondo general de las pantallas. */
  background: '#F4F7F6',
  /** `tarjeta`: tarjetas y superficies. */
  surface: '#FFFFFF',

  // --- Apoyo: tintes y textos sobre color ---
  /** `apoyo/verde-claro`: círculo "Todo está bien", píldora de pestaña activa, éxito. */
  primarySoft: '#DDEFEC',
  /** `apoyo/ambar-circulo`: círculo del icono de pastilla. */
  accentSoft: '#FCE9CC',
  /** `apoyo/ambar-fondo`: fondo del aviso "No hay internet". */
  warningBackground: '#FDF3E3',
  /** `apoyo/ambar-texto-aviso`: texto del aviso "No hay internet". */
  warningText: '#6B4106',
  /** `apoyo/ambar-texto`: texto e iconos sobre tintes ámbar. */
  accentText: '#8A5509',
  /** `apoyo/alerta-fondo`: fondo de la alerta de interacción. */
  dangerBackground: '#FBE9E9',
  /** `apoyo/alerta-texto`: texto de la alerta de interacción. */
  dangerText: '#7A1A1A',
  /** `apoyo/alerta-icono`: icono de la alerta de interacción. */
  dangerIcon: '#9B2222',
  /** `apoyo/texto-secundario`: texto secundario y pestañas inactivas. */
  textSecondary: '#4A5A6C',
  /** `apoyo/borde`: bordes y separadores. */
  border: '#E3E9E7',

  /** Texto e iconos sobre `primary` (Inicio, botón primario). */
  onPrimary: '#FFFFFF',
} as const;

export type ColorToken = keyof typeof colors;

/**
 * Familias tipográficas (DOS-42). Los archivos se cargan en `src/ui/fonts.ts`.
 * En Android una fuente propia no admite `fontWeight`: cada peso es una familia distinta.
 */
export const fontFamily = {
  /** Nunito ExtraBold 800: títulos 34 y 32, logotipo. */
  headingExtraBold: 'Nunito_800ExtraBold',
  /** Nunito Bold 700: títulos 28. */
  headingBold: 'Nunito_700Bold',
  /** Atkinson Hyperlegible Regular 400: cuerpo y navegación. */
  body: 'AtkinsonHyperlegible_400Regular',
  /** Atkinson Hyperlegible Bold 700: botones, cuerpo en negrita, pestaña activa. */
  bodyBold: 'AtkinsonHyperlegible_700Bold',
} as const;

/** Tamaños de texto (px). Nada por debajo de `min`. */
export const fontSize = {
  title34: 34,
  title32: 32,
  title28: 28,
  button: 24,
  body: 22,
  /** Mínimo absoluto: navegación, etiquetas pequeñas. */
  min: 18,
} as const;

/** Interlineado relativo al tamaño (Figma: títulos 120 %, cuerpo 135 %). */
export const lineHeight = {
  tight: 1.2,
  body: 1.35,
} as const;

/** Espaciados (px). Margen lateral de pantalla: `lg` (24). */
export const spacing = {
  xxs: 4,
  xs: 8,
  sm: 12,
  md: 16,
  lg: 24,
  xl: 32,
  xxl: 48,
} as const;

/** Radios de esquina (px). */
export const radius = {
  /** Pestaña activa, preguntas rápidas, aviso ámbar. */
  md: 20,
  /** Botones grandes, tarjetas, alerta roja. */
  lg: 24,
  /** Círculos (logo, micrófono, check). */
  full: 999,
} as const;

/** Grosores de borde (px). */
export const borderWidth = {
  /** Tarjetas, separadores, barra de pestañas, aviso ámbar. */
  thin: 2,
  /** Botón contorno y alerta roja. */
  thick: 3,
} as const;

/** Tamaños táctiles mínimos (dp). */
export const touch = {
  /** Mínimo para cualquier elemento tocable. */
  min: 56,
  /** Botón grande (Figma "Botón grande"). */
  button: 80,
} as const;

/** Tamaños de icono (px). */
export const iconSize = {
  sm: 28,
  md: 32,
  lg: 36,
  xl: 56,
} as const;

/**
 * Estilos de texto de Figma (DOS-53): familia + tamaño + interlineado.
 * `AppText` los usa como variantes.
 */
export const typography = {
  /** Dosia/Título 34 — Nunito ExtraBold. */
  title34: { fontFamily: fontFamily.headingExtraBold, fontSize: 34, lineHeight: Math.round(34 * 1.2) },
  /** Dosia/Título 32 — Nunito ExtraBold. */
  title32: { fontFamily: fontFamily.headingExtraBold, fontSize: 32, lineHeight: Math.round(32 * 1.2) },
  /** Dosia/Título 28 — Nunito Bold. */
  title28: { fontFamily: fontFamily.headingBold, fontSize: 28, lineHeight: Math.round(28 * 1.2) },
  /** Dosia/Botón 24 — Atkinson Hyperlegible Bold. */
  button: { fontFamily: fontFamily.bodyBold, fontSize: 24, lineHeight: Math.round(24 * 1.2) },
  /** Dosia/Cuerpo 22 — Atkinson Hyperlegible Regular. */
  body: { fontFamily: fontFamily.body, fontSize: 22, lineHeight: Math.round(22 * 1.35) },
  /** Dosia/Cuerpo 22 Bold — Atkinson Hyperlegible Bold. */
  bodyBold: { fontFamily: fontFamily.bodyBold, fontSize: 22, lineHeight: Math.round(22 * 1.35) },
  /** Dosia/Navegación 18 — Atkinson Hyperlegible Regular (mínimo absoluto). */
  small: { fontFamily: fontFamily.body, fontSize: 18, lineHeight: Math.round(18 * 1.2) },
  /** Dosia/Navegación 18 Bold — Atkinson Hyperlegible Bold. */
  smallBold: { fontFamily: fontFamily.bodyBold, fontSize: 18, lineHeight: Math.round(18 * 1.2) },
} as const;

export type TypographyVariant = keyof typeof typography;

export const theme = {
  colors,
  fontFamily,
  typography,
  fontSize,
  lineHeight,
  spacing,
  radius,
  borderWidth,
  touch,
  iconSize,
} as const;
export type Theme = typeof theme;
