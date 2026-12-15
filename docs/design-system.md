# Dosia · Guía del Design System (app móvil)

**Ticket:** DOS-51 · **Épica:** DOS-37 · **Fuente de diseño:** Figma "Dosia – App Pastillero Inteligente" (tableros 01 a 04 de la documentación de diseño).

Esta guía es para **Dev 2** (Hoy, Mi Pastillero) y **Dev 3** (Preguntar, Auth). Todo lo que se ve en pantalla sale de aquí: nada de colores, tamaños o fuentes sueltas.

```ts
import { colors, spacing, radius, typography } from '@/ui/theme';
import { AppText, Button, Card, Logo, ScreenContainer, ScreenHeader, StatusBanner } from '@/ui/components';
```

> **Vitrina en vivo:** en desarrollo, Inicio muestra el enlace "Ver Design System (solo desarrollo)". También puedes abrir la ruta `/dev/design-system`. Ahí se ven todos los componentes y sus variantes.

## 1. Principios

1. **Calma y confianza:** superficies planas, sin degradados ni sombras fuertes.
2. **Rojo solo para peligro real** (interacción peligrosa, dosis omitida). **Ámbar = atención tranquila**, nunca error.
3. **El estado nunca depende solo del color:** siempre icono + texto.
4. **Grande y claro:** cuerpo de 22 px, mínimo 18 px, botones de 80 dp.
5. **Máximo 4 o 5 componentes principales por pantalla.**

## 2. Tokens (`src/ui/theme.ts`)

### Colores

| Token                                            | Hex                               | Uso                                                                     |
| ------------------------------------------------ | --------------------------------- | ----------------------------------------------------------------------- |
| `primary`                                        | `#0F6E6E`                         | Botones principales, isotipo, pestaña activa, fondo de Inicio           |
| `text`                                           | `#16263A`                         | Títulos y cuerpo                                                        |
| `accent`                                         | `#F2A541`                         | Toma actual, aviso sin internet, mitad del logo. **No usar como texto** |
| `danger`                                         | `#D64545`                         | Bordes e iconos de peligro. **No usar como texto**: usa `dangerText`    |
| `background`                                     | `#F4F7F6`                         | Fondo general                                                           |
| `surface`                                        | `#FFFFFF`                         | Tarjetas                                                                |
| `primarySoft`                                    | `#DDEFEC`                         | Círculo "Todo está bien", píldora de pestaña activa, éxito              |
| `accentSoft`                                     | `#FCE9CC`                         | Círculo del icono de pastilla                                           |
| `warningBackground` / `warningText`              | `#FDF3E3` / `#6B4106`             | Aviso "No hay internet"                                                 |
| `accentText`                                     | `#8A5509`                         | Texto e iconos sobre tintes ámbar                                       |
| `dangerBackground` / `dangerText` / `dangerIcon` | `#FBE9E9` / `#7A1A1A` / `#9B2222` | Alerta de interacción                                                   |
| `textSecondary`                                  | `#4A5A6C`                         | Texto secundario, pestañas inactivas                                    |
| `border`                                         | `#E3E9E7`                         | Bordes y separadores                                                    |
| `onPrimary`                                      | `#FFFFFF`                         | Texto e iconos sobre `primary`                                          |

### Tipografía

Las fuentes se cargan una sola vez en `app/_layout.tsx` (DOS-42). Usa siempre `AppText` con una variante:

| Variante              | Fuente                        | Tamaño | Uso                                        |
| --------------------- | ----------------------------- | ------ | ------------------------------------------ |
| `title34`             | Nunito ExtraBold              | 34     | Logotipo, estado grande ("Todo está bien") |
| `title32`             | Nunito ExtraBold              | 32     | Título de pantalla                         |
| `title28`             | Nunito Bold                   | 28     | Subtítulos, frase de Inicio                |
| `button`              | Atkinson Hyperlegible Bold    | 24     | Botones (lo pone `Button`)                 |
| `body`                | Atkinson Hyperlegible Regular | 22     | Texto normal (por defecto)                 |
| `bodyBold`            | Atkinson Hyperlegible Bold    | 22     | Datos destacados, títulos de aviso         |
| `small` / `smallBold` | Atkinson Hyperlegible         | 18     | Navegación y etiquetas (mínimo absoluto)   |

### Espaciado, radios y bordes

| Token         | Valores                                                                                                            |
| ------------- | ------------------------------------------------------------------------------------------------------------------ |
| `spacing`     | `xxs 4 · xs 8 · sm 12 · md 16 · lg 24 · xl 32 · xxl 48` (margen lateral de pantalla: `lg`)                         |
| `radius`      | `md 20` (pestaña activa, aviso ámbar, preguntas rápidas) · `lg 24` (botones, tarjetas, alerta) · `full` (círculos) |
| `borderWidth` | `thin 2` (tarjetas, separadores) · `thick 3` (botón contorno, alerta roja)                                         |
| `touch`       | `min 56` (cualquier elemento tocable) · `button 80` (botón grande)                                                 |
| `iconSize`    | `sm 28 · md 32 · lg 36 · xl 56`                                                                                    |

## 3. Componentes (`src/ui/components`)

### `ScreenContainer`: base de toda pantalla

Pone el fondo `#F4F7F6`, la safe area, el margen de 24 px y el scroll.

```tsx
<ScreenContainer>
  <ScreenHeader title="Hoy" />
  {/* contenido */}
</ScreenContainer>

// "Deslizar para actualizar"
<ScreenContainer refreshControl={<RefreshControl refreshing={loading} onRefresh={reload} />}>
```

### `ScreenHeader`: logo de 52 px + título 32

```tsx
<ScreenHeader title="Mi Pastillero" />
<ScreenHeader title="Preguntar" right={<IconButtonCerrarSesion />} />
```

### `AppText`

```tsx
<AppText variant="title32">Hola, Rosa</AppText>               {/* se anuncia como encabezado */}
<AppText>Es hora de tu pastilla</AppText>                      {/* body por defecto */}
<AppText variant="bodyBold" color={colors.primary}>8:00 a. m.</AppText>
<AppText color={colors.textSecondary}>Siguiente toma: 2:00 p. m.</AppText>
```

### `Button`

| Variante                 | Aspecto                      | Dónde                                   |
| ------------------------ | ---------------------------- | --------------------------------------- |
| `primary` (por defecto)  | Fondo primario, texto blanco | Acción principal ("Ya la tomé")         |
| `secondary` + `bordered` | Blanco con borde primario    | Acción secundaria sobre fondo claro     |
| `secondary`              | Blanco, texto primario       | Sobre fondo primario ("Comenzar")       |
| `outline`                | Borde blanco, texto blanco   | Sobre fondo primario ("Soy cuidador/a") |

```tsx
import { Check } from 'lucide-react-native';

<Button label="Ya la tomé" icon={Check} onPress={registrarToma} />
<Button label="Reintentar" variant="secondary" bordered onPress={reload} />
<Button label="Guardando" loading onPress={() => {}} />
```

### `Card`

```tsx
<Card>
  <AppText variant="bodyBold">Losartán 50 mg</AppText>
  <AppText color={colors.textSecondary}>1 pastilla · 8:00 a. m.</AppText>
</Card>

<Card centered accessibilityLabel="Pastillero: todo está bien. Batería para 12 días.">
  ...
</Card>
```

### `StatusBanner`: siempre icono + texto

```tsx
// Ámbar: sin internet (Dev 2)
<StatusBanner tone="warning" message="No hay internet. No te preocupes: tus tomas se guardan y se envían solas a tu familia." />

// Rojo: SOLO cuando el backend marca is_danger_alert (Dev 3)
<StatusBanner tone="danger" title="Interacción peligrosa" message={answer.answer_text} />

// Verde: confirmación, con contenido extra (Dev 2: "Deshacer" durante 5 s)
<StatusBanner tone="success" message="Toma registrada">
  <Pressable accessibilityRole="button" onPress={deshacer}><AppText variant="bodyBold">Deshacer</AppText></Pressable>
</StatusBanner>
```

`warning` y `danger` se anuncian solos al lector de pantalla. `success` no interrumpe.

### `Logo`

```tsx
<Logo />                                  {/* 52 px, se anuncia como "Dosia" */}
<Logo size={100} withTile />              {/* sobre fondo primario: círculo blanco */}
<Logo accessibilityLabel={null} />        {/* decorativo, si al lado ya dice "Dosia" */}
```

### `TabBar`

La usa `app/(tabs)/_layout.tsx`, así que no hace falta importarla. Para **añadir una pestaña**: crea `app/(tabs)/<ruta>.tsx` y agrega `<Tabs.Screen name="<ruta>" options={{ title, tabBarIcon }} />` en el layout. Recuerda que el diseño prevé **3 pestañas**.

## 4. Navegación

```
app/_layout.tsx        Stack raíz (fuentes + AuthProvider)
├── index.tsx          Inicio / bienvenida → "Comenzar" abre /hoy, "Soy cuidador/a" abre /cuidador
├── login.tsx          (Dev 3)
├── cuidador.tsx       Placeholder del cuidador (DOS-49)
├── dev/design-system  Vitrina (solo desarrollo)
└── (tabs)/            Requiere sesión; sin sesión redirige a /login
    ├── hoy.tsx        (Dev 2)
    ├── pastillero.tsx (Dev 2)
    └── ask.tsx        (Dev 3)
```

Con la sesión iniciada, Inicio entra directo a `/hoy`.

## 5. Íconos

Se usa **Lucide** (`lucide-react-native`, licencia ISC), con un solo estilo de línea. Los del diseño son: `Sun`, `Pill`, `Mic`, `Clock`, `Check`, `Undo2`, `Battery`, `WifiOff` y `TriangleAlert`. Siempre van acompañados de texto. Tamaños: 28 a 36 px en contenido y 56 a 80 px en elementos destacados (micrófono, check).

## 6. Checklist antes de abrir un Pull Request

- [ ] Sin colores ni tamaños sueltos: todo sale de `@/ui/theme`.
- [ ] Texto con `AppText`; ningún tamaño menor a 18 px.
- [ ] Todo lo tocable tiene `accessibilityRole` y `accessibilityLabel`, y mide al menos 56 dp.
- [ ] El estado se entiende sin color (icono + texto).
- [ ] Rojo solo para peligro real.
- [ ] `npm run typecheck`, `npm run lint` y `npm test` en verde.
