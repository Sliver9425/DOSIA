import { render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { colors, typography } from '../../theme';
import { AppText, MAX_FONT_SCALE } from '../AppText';
import { ScreenContainer } from '../ScreenContainer';

describe('AppText', () => {
  it('usa cuerpo 22 en color de texto por defecto', async () => {
    await render(<AppText>Hola, Rosa</AppText>);
    const style = StyleSheet.flatten(screen.getByText('Hola, Rosa').props.style);
    expect(style).toMatchObject({ ...typography.body, color: colors.text });
  });

  it('anuncia los títulos como encabezado', async () => {
    await render(<AppText variant="title34">Mi Pastillero</AppText>);
    expect(screen.getByRole('header', { name: 'Mi Pastillero' })).toBeTruthy();
  });

  it('el cuerpo no es encabezado', async () => {
    await render(<AppText>Texto normal</AppText>);
    expect(screen.queryByRole('header')).toBeNull();
  });

  it('respeta el tamaño de letra del sistema con tope', async () => {
    await render(<AppText>Escala</AppText>);
    const text = screen.getByText('Escala');
    expect(text.props.allowFontScaling).toBe(true);
    expect(text.props.maxFontSizeMultiplier).toBe(MAX_FONT_SCALE);
  });
});

describe('ScreenContainer', () => {
  it('pinta el fondo general por defecto', async () => {
    await render(
      <ScreenContainer testID="screen">
        <AppText>Contenido</AppText>
      </ScreenContainer>,
    );
    const style = StyleSheet.flatten(screen.getByTestId('screen').props.style);
    expect(style.backgroundColor).toBe(colors.background);
    expect(screen.getByText('Contenido')).toBeTruthy();
  });

  it('acepta otro fondo (Inicio usa el primario)', async () => {
    await render(
      <ScreenContainer testID="screen" backgroundColor={colors.primary} scroll={false}>
        <AppText>Inicio</AppText>
      </ScreenContainer>,
    );
    expect(StyleSheet.flatten(screen.getByTestId('screen').props.style).backgroundColor).toBe(colors.primary);
  });
});
