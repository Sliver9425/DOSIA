import { render, screen } from '@testing-library/react-native';

import { DesignSystemShowcase } from '../DesignSystemShowcase';

describe('DesignSystemShowcase', () => {
  it('muestra todas las secciones del Design System', async () => {
    await render(<DesignSystemShowcase onBack={() => {}} />);
    for (const section of ['Colores', 'Tipografía', 'Botones', 'Tarjeta', 'Avisos', 'Logo']) {
      expect(screen.getByRole('header', { name: section })).toBeTruthy();
    }
    expect(screen.getByText('primary')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Contorno' })).toBeTruthy();
  });
});
