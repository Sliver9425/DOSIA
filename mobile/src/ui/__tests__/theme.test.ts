import { colors, fontSize, touch } from '../theme';

describe('tokens del Design System', () => {
  it('todos los colores son hex de 6 dígitos', () => {
    for (const value of Object.values(colors)) {
      expect(value).toMatch(/^#[0-9A-F]{6}$/);
    }
  });

  it('usa la paleta principal de la línea gráfica', () => {
    expect(colors).toMatchObject({
      primary: '#0F6E6E',
      text: '#16263A',
      accent: '#F2A541',
      danger: '#D64545',
      background: '#F4F7F6',
    });
  });

  it('ningún tamaño de texto baja de 18 px', () => {
    expect(Math.min(...Object.values(fontSize))).toBeGreaterThanOrEqual(18);
  });

  it('las áreas táctiles miden al menos 56 dp', () => {
    expect(Math.min(...Object.values(touch))).toBeGreaterThanOrEqual(56);
  });
});
