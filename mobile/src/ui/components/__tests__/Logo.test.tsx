import { render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { colors } from '../../theme';
import { Logo } from '../Logo';

describe('Logo', () => {
  it('se anuncia como imagen "Dosia"', async () => {
    await render(<Logo />);
    expect(screen.getByRole('image', { name: 'Dosia' })).toBeTruthy();
  });

  it('acepta otra etiqueta accesible', async () => {
    await render(<Logo accessibilityLabel="Logo de Dosia" />);
    expect(screen.getByLabelText('Logo de Dosia')).toBeTruthy();
  });

  it('puede ser decorativo (oculto al lector de pantalla)', async () => {
    await render(<Logo accessibilityLabel={null} />);
    expect(screen.queryByRole('image')).toBeNull();
  });

  it('con círculo blanco para fondo primario, 1.68 veces el corazón', async () => {
    await render(<Logo size={100} withTile testID="logo" />);
    const style = StyleSheet.flatten(screen.getByTestId('logo').props.style);
    expect(style).toMatchObject({ backgroundColor: colors.surface, width: 168, height: 168, borderRadius: 84 });
  });
});
