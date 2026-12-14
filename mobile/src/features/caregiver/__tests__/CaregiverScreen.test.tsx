import { fireEvent, render, screen } from '@testing-library/react-native';

import { CaregiverScreen } from '../CaregiverScreen';

function setup(isCaregiver = false) {
  const onBack = jest.fn();
  const onSignIn = jest.fn();
  return { onBack, onSignIn, ui: <CaregiverScreen isCaregiver={isCaregiver} onBack={onBack} onSignIn={onSignIn} /> };
}

describe('CaregiverScreen', () => {
  it('sin sesión de cuidador ofrece entrar', async () => {
    const { ui, onSignIn } = setup();
    await render(ui);
    expect(screen.getByRole('header', { name: 'Soy cuidador/a' })).toBeTruthy();
    fireEvent.press(screen.getByRole('button', { name: 'Entrar como cuidador/a' }));
    expect(onSignIn).toHaveBeenCalledTimes(1);
  });

  it('con rol caregiver confirma la sesión y no pide entrar', async () => {
    const { ui } = setup(true);
    await render(ui);
    expect(screen.getByText('Entraste como cuidador/a')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Entrar como cuidador/a' })).toBeNull();
  });

  it('"Volver" regresa al inicio', async () => {
    const { ui, onBack } = setup();
    await render(ui);
    fireEvent.press(screen.getByRole('button', { name: 'Volver al inicio' }));
    expect(onBack).toHaveBeenCalledTimes(1);
  });
});
