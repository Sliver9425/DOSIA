import { fireEvent, render, screen } from '@testing-library/react-native';
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { StyleSheet } from 'react-native';

import { colors } from '../../theme';
import { TabBar } from '../TabBar';

const ROUTES = [
  { key: 'hoy-1', name: 'hoy', title: 'Hoy' },
  { key: 'pastillero-1', name: 'pastillero', title: 'Pastillero', a11y: 'Mi Pastillero' },
  { key: 'ask-1', name: 'ask', title: 'Preguntar' },
];

function setup(activeIndex = 0, defaultPrevented = false) {
  const emitter = { emit: jest.fn().mockReturnValue({ defaultPrevented }) };
  const navigateToTab = jest.fn();
  const icon = jest.fn(() => null);
  const props = {
    state: { index: activeIndex, routes: ROUTES.map(({ key, name }) => ({ key, name })) },
    descriptors: Object.fromEntries(
      ROUTES.map((r) => [r.key, { options: { title: r.title, tabBarAccessibilityLabel: r.a11y, tabBarIcon: icon } }]),
    ),
    emitter,
    navigateToTab,
    insets: { top: 0, bottom: 34, left: 0, right: 0 },
  } as unknown as BottomTabBarProps;
  return { props, emitter, navigateToTab, icon };
}

describe('TabBar', () => {
  it('muestra las 3 pestañas con icono y etiqueta', async () => {
    const { props, icon } = setup();
    await render(<TabBar {...props} />);
    expect(screen.getAllByRole('tab')).toHaveLength(3);
    expect(screen.getByText('Hoy')).toBeTruthy();
    expect(screen.getByText('Pastillero')).toBeTruthy();
    expect(screen.getByText('Preguntar')).toBeTruthy();
    expect(icon).toHaveBeenCalledTimes(3);
  });

  it('marca la pestaña activa con píldora #DDEFEC y texto primario', async () => {
    const { props, icon } = setup(1);
    await render(<TabBar {...props} />);
    const active = screen.getByRole('tab', { name: 'Mi Pastillero' });
    expect(active.props.accessibilityState).toMatchObject({ selected: true });
    expect(StyleSheet.flatten(active.props.style).backgroundColor).toBe(colors.primarySoft);
    expect(StyleSheet.flatten(screen.getByText('Pastillero').props.style).color).toBe(colors.primary);
    expect(icon).toHaveBeenCalledWith({ focused: true, color: colors.primary, size: 30 });
  });

  it('las inactivas van en #4A5A6C', async () => {
    const { props } = setup(1);
    await render(<TabBar {...props} />);
    expect(StyleSheet.flatten(screen.getByText('Hoy').props.style).color).toBe(colors.textSecondary);
    expect(screen.getByRole('tab', { name: 'Hoy' }).props.accessibilityState).toMatchObject({ selected: false });
  });

  it('al tocar otra pestaña navega a ella', async () => {
    const { props, emitter, navigateToTab } = setup(0);
    await render(<TabBar {...props} />);
    fireEvent.press(screen.getByRole('tab', { name: 'Preguntar' }));
    expect(emitter.emit).toHaveBeenCalledWith({ type: 'tabPress', target: 'ask-1', canPreventDefault: true });
    expect(navigateToTab).toHaveBeenCalledWith('ask-1');
  });

  it('no navega si ya está en esa pestaña', async () => {
    const { props, navigateToTab } = setup(0);
    await render(<TabBar {...props} />);
    fireEvent.press(screen.getByRole('tab', { name: 'Hoy' }));
    expect(navigateToTab).not.toHaveBeenCalled();
  });

  it('respeta un tabPress cancelado', async () => {
    const { props, navigateToTab } = setup(0, true);
    await render(<TabBar {...props} />);
    fireEvent.press(screen.getByRole('tab', { name: 'Preguntar' }));
    expect(navigateToTab).not.toHaveBeenCalled();
  });
});
