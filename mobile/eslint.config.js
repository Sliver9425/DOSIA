// ESLint (flat config) para la app móvil de Dosia (DOS-40).
// Base: reglas oficiales de Expo. Prettier se encarga del formato, por eso
// eslint-config-prettier desactiva las reglas de estilo que chocarían con él.
const { defineConfig } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');
const prettierConfig = require('eslint-config-prettier');

module.exports = defineConfig([
  expoConfig,
  prettierConfig,
  {
    rules: {
      // Aviso (no error) mientras Dev 3 ajusta useSpeechInput.ts, que asigna un ref durante el render.
      'react-hooks/refs': 'warn',
    },
  },
  {
    ignores: ['dist/*', '.expo/*', 'coverage/*', 'android/*', 'ios/*'],
  },
]);
