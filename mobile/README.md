# Dosia · App móvil

App en React Native + Expo (Expo Router) + TypeScript para adultos mayores y sus cuidadores.

## Arrancar

```bash
cd mobile
npm install
cp .env.example .env      # PowerShell: Copy-Item .env.example .env
npx expo start -c         # escanea el QR con Expo Go
```

## Scripts

| Comando                | Qué hace                                                                                |
| ---------------------- | --------------------------------------------------------------------------------------- |
| `npm start`            | Arranca Metro/Expo                                                                      |
| `npm run typecheck`    | Revisa tipos con TypeScript                                                             |
| `npm test`             | Tests con Jest (`jest-expo`)                                                            |
| `npm run lint`         | ESLint con las reglas de Expo                                                           |
| `npm run format`       | Formatea con Prettier (solo los archivos que tocaste: `npx prettier --write <archivo>`) |
| `npm run format:check` | Revisa el formato sin cambiar nada                                                      |

## Estructura de carpetas (Clean Architecture ligera)

```
mobile/
├── app/                      Rutas de Expo Router (solo pantallas y layouts; nada de lógica de negocio)
│   ├── _layout.tsx           Stack raíz: proveedores globales (auth, fuentes)
│   ├── index.tsx             Inicio (bienvenida)
│   ├── (tabs)/               Pestañas: Hoy, Mi Pastillero, Preguntar
│   └── ...                   Otras rutas (login, cuidador, dev/...)
├── src/
│   ├── config/               Lectura de variables de entorno
│   ├── services/             Adaptadores externos: cliente HTTP de la API, Supabase, almacenamiento
│   │   └── api/              Un archivo por recurso del backend (`me.ts`, ...) con su parser del contrato
│   ├── features/<feature>/   Lógica por funcionalidad: hooks, servicios, mensajes y sus tests
│   │                         (auth, assistant, today, dispenser, offline-queue, ...)
│   └── ui/                   Design System compartido
│       ├── theme.ts          Tokens: colores, tipografía, espaciado, radios, bordes
│       ├── fonts.ts          Carga de fuentes (Nunito y Atkinson Hyperlegible)
│       └── components/       Componentes base reutilizables
└── assets/                   Íconos e imágenes de la app
```

### Reglas

1. **`app/` solo compone pantallas.** La lógica va en `src/features/<feature>` y el acceso a red en `src/services`.
2. **Nada de colores ni tamaños sueltos.** Todo sale de `@/ui/theme` y de `@/ui/components`.
3. **Imports con alias:** `@/` apunta a `src/` (`import { Button } from '@/ui/components'`).
4. **Tests junto al código** en carpetas `__tests__/`.
5. **Accesibilidad primero:** texto ≥ 18 px, áreas táctiles ≥ 56 dp, y el estado nunca depende solo del color.

### Quién trabaja dónde

| Épica                                         | Dev   | Carpetas principales                                                                                                            |
| --------------------------------------------- | ----- | ------------------------------------------------------------------------------------------------------------------------------- |
| DOS-37 Sistema de Diseño, Navegación e Inicio | Dev 1 | `src/ui/`, `app/_layout.tsx`, `app/index.tsx`, `app/(tabs)/_layout.tsx`, `app/cuidador.tsx`                                     |
| DOS-38 Hoy, Pastillero y Cola Offline         | Dev 2 | `app/(tabs)/hoy.tsx`, `app/(tabs)/pastillero.tsx`, `src/features/today`, `src/features/dispenser`, `src/features/offline-queue` |
| DOS-39 Asistente, Auth e Integración API      | Dev 3 | `app/(tabs)/ask.tsx`, `app/login.tsx`, `src/features/assistant`, `src/features/auth`, `src/services`                            |

## Design System

Guía completa en [`docs/design-system.md`](../docs/design-system.md). En desarrollo, Inicio muestra el enlace
"Ver Design System (solo desarrollo)" con todos los componentes (ruta `/dev/design-system`).
Auditoría de accesibilidad: [`docs/accesibilidad-wcag-mobile.md`](../docs/accesibilidad-wcag-mobile.md).

## Git

- Rama por tarea o épica: `feature/DOS-X-descripcion` → Pull Request → merge a `main`.
- Commits: `tipo(mobile): DOS-X descripción` (lo valida `.githooks/commit-msg`; actívalo con `git config core.hooksPath .githooks`).
