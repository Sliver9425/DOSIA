import { fireEvent, render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { colors } from '@/ui/theme';
import { WELCOME_PHRASE, WelcomeScreen } from '../WelcomeScreen';

describe('WelcomeScreen (Inicio)', () => {
  it('muestra el logotipo, la frase y los dos botones', async () => {
    await render(<WelcomeScreen onStart={() => {}} onCaregiver={() => {}} />);
    expect(screen.getByRole('header', { name: 'Dosia' })).toBeTruthy();
    expect(screen.getByText(WELCOME_PHRASE)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Comenzar' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Soy cuidador/a' })).toBeTruthy();
  });

  it('usa fondo primario y texto blanco', async () => {
    await render(<WelcomeScreen onStart={() => {}} />);
    expect(StyleSheet.flatten(screen.getByText(WELCOME_PHRASE).props.style).color).toBe(colors.onPrimary);
  });

  it('"Comenzar" llama a onStart', async () => {
    const onStart = jest.fn();
    await render(<WelcomeScreen onStart={onStart} />);
    fireEvent.press(screen.getByRole('button', { name: 'Comenzar' }));
    expect(onStart).toHaveBeenCalledTimes(1);
  });

  it('"Soy cuidador/a" queda deshabilitado si no hay destino', async () => {
    await render(<WelcomeScreen onStart={() => {}} />);
    expect(screen.getByRole('button', { name: 'Soy cuidador/a' }).props.accessibilityState).toMatchObject({
      disabled: true,
    });
  });
});

describe('enlace al Design System', () => {
  it('solo aparece si se pasa onOpenDesignSystem', async () => {
    const onOpen = jest.fn();
    await render(<WelcomeScreen onStart={() => {}} onOpenDesignSystem={onOpen} />);
    fireEvent.press(screen.getByRole('link', { name: 'Ver Design System (solo desarrollo)' }));
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it('no aparece en producción', async () => {
    await render(<WelcomeScreen onStart={() => {}} />);
    expect(screen.queryByRole('link')).toBeNull();
  });
});
