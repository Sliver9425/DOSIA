import { colors, fontFamily, fontSize, touch, typography } from '../theme';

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

describe('tipografía', () => {
  it('títulos en Nunito y contenido en Atkinson Hyperlegible', () => {
    expect(typography.title34.fontFamily).toBe(fontFamily.headingExtraBold);
    expect(typography.title28.fontFamily).toBe(fontFamily.headingBold);
    expect(typography.body.fontFamily).toBe(fontFamily.body);
    expect(typography.button).toMatchObject({ fontFamily: fontFamily.bodyBold, fontSize: 24 });
  });

  it('cada estilo de texto mide al menos 18 px', () => {
    for (const style of Object.values(typography)) {
      expect(style.fontSize).toBeGreaterThanOrEqual(18);
    }
  });
});
