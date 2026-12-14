/**
 * Auditoría de accesibilidad WCAG 2.1 AA del Design System y la navegación (DOS-50).
 * Informe completo: docs/accesibilidad-wcag-mobile.md
 */
import { render, screen } from '@testing-library/react-native';
import type { BottomTabBarProps } from 'expo-router/js-tabs';

import { CaregiverScreen } from '@/features/caregiver/CaregiverScreen';
import { WelcomeScreen } from '@/features/welcome/WelcomeScreen';
import { Button } from '../components/Button';
import { StatusBanner } from '../components/StatusBanner';
import { TAB_LABEL_MAX_SCALE, TabBar } from '../components/TabBar';
import { colors, fontSize, touch, typography } from '../theme';

// --- Contraste (WCAG 2.1, criterio 1.4.3 y 1.4.11) ---

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/** Cada combinación de texto que usa la app: debe llegar a 4.5:1. */
const TEXT_PAIRS: [string, string, string][] = [
  ['texto sobre fondo', colors.text, colors.background],
  ['texto sobre tarjeta', colors.text, colors.surface],
  ['texto secundario sobre fondo', colors.textSecondary, colors.background],
  ['texto secundario sobre tarjeta', colors.textSecondary, colors.surface],
  ['blanco sobre primario (Inicio, botón primario)', colors.onPrimary, colors.primary],
  ['primario sobre tarjeta (botón claro, enlaces)', colors.primary, colors.surface],
  ['primario sobre fondo', colors.primary, colors.background],
  ['primario sobre verde claro (pestaña activa)', colors.primary, colors.primarySoft],
  ['texto sobre verde claro (aviso de éxito)', colors.text, colors.primarySoft],
  ['aviso ámbar (sin internet)', colors.warningText, colors.warningBackground],
  ['ámbar sobre círculo de pastilla', colors.accentText, colors.accentSoft],
  ['alerta roja', colors.dangerText, colors.dangerBackground],
];

/** Iconos y elementos gráficos con significado: deben llegar a 3:1. */
const GRAPHIC_PAIRS: [string, string, string][] = [
  ['icono ámbar del aviso', colors.accentText, colors.warningBackground],
  ['icono de la alerta roja', colors.dangerIcon, colors.dangerBackground],
  ['borde de la alerta roja', colors.danger, colors.dangerBackground],
  ['icono de pestaña inactiva', colors.textSecondary, colors.surface],
  ['borde blanco del botón contorno sobre primario', colors.onPrimary, colors.primary],
];

describe('contraste de color', () => {
  it.each(TEXT_PAIRS)('%s ≥ 4.5:1', (_name, fg, bg) => {
    expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(GRAPHIC_PAIRS)('%s ≥ 3:1', (_name, fg, bg) => {
    expect(contrast(fg, bg)).toBeGreaterThanOrEqual(3);
  });

  it('el rojo y el ámbar puros NO sirven como color de texto (por eso existen dangerText y accentText)', () => {
    expect(contrast(colors.danger, colors.surface)).toBeLessThan(4.5);
    expect(contrast(colors.accent, colors.surface)).toBeLessThan(4.5);
  });
});

// --- Tamaños ---

describe('tamaños de texto y áreas táctiles', () => {
  it('ningún estilo de texto baja de 18 px', () => {
    expect(Math.min(...Object.values(typography).map((t) => t.fontSize))).toBeGreaterThanOrEqual(fontSize.min);
  });

  it('las áreas táctiles miden al menos 56 dp', () => {
    expect(touch.min).toBeGreaterThanOrEqual(56);
    expect(touch.button).toBeGreaterThanOrEqual(56);
  });

  it('las etiquetas de pestaña pueden crecer sin cortarse por debajo de 18 px', () => {
    expect(TAB_LABEL_MAX_SCALE).toBeGreaterThan(1);
    expect(fontSize.min * TAB_LABEL_MAX_SCALE * 0.75).toBeGreaterThanOrEqual(fontSize.min);
  });
});

// --- Roles y etiquetas en todo lo interactivo ---

function tabBarProps(): BottomTabBarProps {
  const routes = [
    { key: 'hoy', name: 'hoy' },
    { key: 'pastillero', name: 'pastillero' },
    { key: 'ask', name: 'ask' },
  ];
  return {
    state: { index: 0, routes },
    descriptors: {
      hoy: { options: { title: 'Hoy' } },
      pastillero: { options: { title: 'Pastillero', tabBarAccessibilityLabel: 'Mi Pastillero' } },
      ask: { options: { title: 'Preguntar' } },
    },
    emitter: { emit: () => ({ defaultPrevented: false }) },
    navigateToTab: () => {},
    insets: { top: 0, bottom: 0, left: 0, right: 0 },
  } as unknown as BottomTabBarProps;
}

describe('roles y etiquetas accesibles', () => {
  it('Inicio: título como encabezado y dos botones con nombre', async () => {
    await render(<WelcomeScreen onStart={() => {}} onCaregiver={() => {}} />);
    expect(screen.getByRole('header', { name: 'Dosia' })).toBeTruthy();
    expect(screen.getAllByRole('button').map((b) => b.props.accessibilityLabel)).toEqual([
      'Comenzar',
      'Soy cuidador/a',
    ]);
  });

  it('pestañas: rol "tab", nombre y estado seleccionado', async () => {
    await render(<TabBar {...tabBarProps()} />);
    const tabs = screen.getAllByRole('tab');
    expect(tabs.map((t) => t.props.accessibilityLabel)).toEqual(['Hoy', 'Mi Pastillero', 'Preguntar']);
    expect(tabs.map((t) => t.props.accessibilityState.selected)).toEqual([true, false, false]);
  });

  it('cuidador: botón "Volver" con nombre descriptivo', async () => {
    await render(<CaregiverScreen isCaregiver={false} onBack={() => {}} onSignIn={() => {}} />);
    expect(screen.getByRole('button', { name: 'Volver al inicio' })).toBeTruthy();
  });

  it('botón con icono: el lector lee la etiqueta, no el icono', async () => {
    await render(<Button label="Entrar" onPress={() => {}} />);
    expect(screen.getByRole('button', { name: 'Entrar' })).toBeTruthy();
  });

  it('avisos de peligro y sin internet se anuncian solos', async () => {
    await render(<StatusBanner tone="danger" title="Interacción peligrosa" message="Habla con tu médico." />);
    expect(screen.getByRole('alert')).toBeTruthy();
  });
});
