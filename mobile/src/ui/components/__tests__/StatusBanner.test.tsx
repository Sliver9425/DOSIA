import { render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { colors } from '../../theme';
import { AppText } from '../AppText';
import { Card } from '../Card';
import { StatusBanner } from '../StatusBanner';

const SIN_INTERNET = 'No hay internet. No te preocupes: tus tomas se guardan y se envían solas a tu familia.';

describe('Card', () => {
  it('es blanca, plana y con borde #E3E9E7', async () => {
    await render(
      <Card testID="card">
        <AppText>Todo está bien</AppText>
      </Card>,
    );
    const style = StyleSheet.flatten(screen.getByTestId('card').props.style);
    expect(style).toMatchObject({ backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 2 });
    expect(style.elevation).toBeUndefined();
    expect(style.shadowOpacity).toBeUndefined();
  });

  it('puede leerse como un solo bloque', async () => {
    await render(
      <Card accessibilityLabel="Pastillero: todo está bien">
        <AppText>Todo está bien</AppText>
      </Card>,
    );
    expect(screen.getByLabelText('Pastillero: todo está bien')).toBeTruthy();
  });
});

describe('StatusBanner', () => {
  it.each([
    ['warning', colors.warningBackground, colors.warningText],
    ['danger', colors.dangerBackground, colors.dangerText],
    ['success', colors.primarySoft, colors.text],
  ] as const)('tono %s usa fondo %s y texto %s', async (tone, background, text) => {
    await render(<StatusBanner tone={tone} message="Mensaje" testID="banner" />);
    expect(StyleSheet.flatten(screen.getByTestId('banner').props.style).backgroundColor).toBe(background);
    expect(StyleSheet.flatten(screen.getByText('Mensaje').props.style).color).toBe(text);
  });

  it('el aviso sin internet se anuncia como alerta', async () => {
    await render(<StatusBanner tone="warning" message={SIN_INTERNET} />);
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(screen.getByText(SIN_INTERNET)).toBeTruthy();
  });

  it('la alerta roja muestra título y mensaje y se anuncia de inmediato', async () => {
    await render(
      <StatusBanner
        tone="danger"
        title="Interacción peligrosa"
        message="Ibuprofeno y Losartán juntos pueden dañar tus riñones. Habla con tu médico."
        testID="banner"
      />,
    );
    expect(screen.getByText('Interacción peligrosa')).toBeTruthy();
    expect(screen.getByTestId('banner').props.accessibilityLiveRegion).toBe('assertive');
  });

  it('el éxito no interrumpe al lector de pantalla con una alerta', async () => {
    await render(<StatusBanner tone="success" message="Toma registrada" />);
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
