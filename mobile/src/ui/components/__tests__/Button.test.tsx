import { fireEvent, render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { colors, touch, typography } from '../../theme';
import { Button } from '../Button';

describe('Button', () => {
  it('es un botón accesible con su etiqueta', async () => {
    await render(<Button label="Comenzar" onPress={() => {}} />);
    expect(screen.getByRole('button', { name: 'Comenzar' })).toBeTruthy();
  });

  it('llama a onPress al tocarlo', async () => {
    const onPress = jest.fn();
    await render(<Button label="Comenzar" onPress={onPress} />);
    fireEvent.press(screen.getByRole('button'));
    expect(onPress).toHaveBeenCalledTimes(1);
  });

  it('no responde ni deja tocar cuando está deshabilitado', async () => {
    const onPress = jest.fn();
    await render(<Button label="Comenzar" onPress={onPress} disabled />);
    const button = screen.getByRole('button');
    fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
    expect(button.props.accessibilityState).toMatchObject({ disabled: true });
  });

  it('marca el estado ocupado mientras carga', async () => {
    await render(<Button label="Guardar" onPress={() => {}} loading />);
    expect(screen.getByRole('button').props.accessibilityState).toMatchObject({ busy: true, disabled: true });
    expect(screen.queryByText('Guardar')).toBeNull();
  });

  it('usa texto de botón 24 Bold y altura táctil de 80 dp', async () => {
    await render(<Button label="Comenzar" onPress={() => {}} testID="btn" />);
    expect(StyleSheet.flatten(screen.getByText('Comenzar').props.style)).toMatchObject(typography.button);
    expect(StyleSheet.flatten(screen.getByTestId('btn').props.style).minHeight).toBe(touch.button);
  });

  it.each([
    ['primary', colors.primary, colors.onPrimary],
    ['secondary', colors.surface, colors.primary],
    ['outline', 'transparent', colors.onPrimary],
  ] as const)('variante %s: fondo %s y texto %s', async (variant, background, text) => {
    await render(<Button label="X" onPress={() => {}} variant={variant} testID="btn" />);
    expect(StyleSheet.flatten(screen.getByTestId('btn').props.style).backgroundColor).toBe(background);
    expect(StyleSheet.flatten(screen.getByText('X').props.style).color).toBe(text);
  });

  it('el secundario sobre fondo claro lleva borde primario', async () => {
    await render(<Button label="X" onPress={() => {}} variant="secondary" bordered testID="btn" />);
    expect(StyleSheet.flatten(screen.getByTestId('btn').props.style).borderColor).toBe(colors.primary);
  });
});
