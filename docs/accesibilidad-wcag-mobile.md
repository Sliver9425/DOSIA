# Dosia · Auditoría de accesibilidad WCAG 2.1 AA (app móvil)

**Ticket:** DOS-50 · **Épica:** DOS-37 (Sistema de Diseño, Navegación e Inicio)
**Alcance:** tokens (`src/ui/theme.ts`), componentes base (`src/ui/components`), navegación con pestañas, Inicio y flujo del cuidador.
**Fuera de alcance:** las pantallas de Dev 2 (Hoy, Mi Pastillero) y Dev 3 (Preguntar, login). Conviene repetir esta auditoría cuando estén listas.

Las comprobaciones automáticas están en `mobile/src/ui/__tests__/accessibility.test.tsx` y corren con `npm test`.

## 1. Contraste de color (criterios 1.4.3 y 1.4.11)

### Texto (mínimo 4.5:1)

| Combinación                                    | Colores               | Contraste | Resultado |
| ---------------------------------------------- | --------------------- | --------- | --------- |
| Texto sobre fondo                              | `#16263A` / `#F4F7F6` | 14.19:1   | ✅ AAA    |
| Texto sobre tarjeta                            | `#16263A` / `#FFFFFF` | 15.30:1   | ✅ AAA    |
| Texto secundario sobre fondo                   | `#4A5A6C` / `#F4F7F6` | 6.56:1    | ✅ AA     |
| Texto secundario sobre tarjeta                 | `#4A5A6C` / `#FFFFFF` | 7.07:1    | ✅ AAA    |
| Blanco sobre primario (Inicio, botón primario) | `#FFFFFF` / `#0F6E6E` | 6.04:1    | ✅ AA     |
| Primario sobre tarjeta (botón claro)           | `#0F6E6E` / `#FFFFFF` | 6.04:1    | ✅ AA     |
| Primario sobre fondo                           | `#0F6E6E` / `#F4F7F6` | 5.60:1    | ✅ AA     |
| Primario sobre verde claro (pestaña activa)    | `#0F6E6E` / `#DDEFEC` | 5.07:1    | ✅ AA     |
| Texto sobre verde claro (éxito)                | `#16263A` / `#DDEFEC` | 12.85:1   | ✅ AAA    |
| Aviso "sin internet"                           | `#6B4106` / `#FDF3E3` | 8.01:1    | ✅ AAA    |
| Ámbar sobre círculo de pastilla                | `#8A5509` / `#FCE9CC` | 5.22:1    | ✅ AA     |
| Alerta de interacción                          | `#7A1A1A` / `#FBE9E9` | 9.01:1    | ✅ AAA    |

### Iconos y elementos gráficos (mínimo 3:1)

| Elemento                  | Colores               | Contraste | Resultado |
| ------------------------- | --------------------- | --------- | --------- |
| Icono del aviso ámbar     | `#8A5509` / `#FDF3E3` | 5.65:1    | ✅        |
| Icono de la alerta roja   | `#9B2222` / `#FBE9E9` | 6.78:1    | ✅        |
| Borde de la alerta roja   | `#D64545` / `#FBE9E9` | 3.74:1    | ✅        |
| Icono de pestaña inactiva | `#4A5A6C` / `#FFFFFF` | 7.07:1    | ✅        |
| Borde del botón contorno  | `#FFFFFF` / `#0F6E6E` | 6.04:1    | ✅        |

## 2. Hallazgos y correcciones

| #   | Hallazgo                                                                                                | Severidad          | Corrección                                                                                                                                                                                                     |
| --- | ------------------------------------------------------------------------------------------------------- | ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | El rojo de alerta `#D64545` sobre blanco da **4.38:1**: no llega a AA como color de texto.              | Media              | Regla en `theme.ts`: `danger` solo para bordes e iconos; el texto de alertas usa `dangerText` (`#7A1A1A`, 9.01:1). `StatusBanner` ya lo aplica, y hay un test que lo comprueba.                                |
| 2   | El acento `#F2A541` sobre blanco da **2.05:1**.                                                         | Media              | Se documenta como **solo decorativo** (mitad del logo, borde del aviso). El texto sobre tintes ámbar usa `accentText` o `warningText`.                                                                         |
| 3   | Con letra del sistema al 200 %, la etiqueta "Pastillero" no cabe en un tercio de la barra y se cortaba. | Alta               | `TabBar`: la etiqueta crece hasta 1.5× y luego se ajusta sin bajar de 18 px (`TAB_LABEL_MAX_SCALE`, `adjustsFontSizeToFit`). El icono siempre acompaña al texto.                                               |
| 4   | El borde de tarjeta `#E3E9E7` sobre blanco da 1.23:1.                                                   | Baja (informativo) | Las tarjetas no son botones: el límite no transmite información, así que 1.4.11 no aplica. Si una tarjeta se vuelve tocable (preguntas rápidas de Dev 3), debe llevar texto claro de acción o borde `#4A5A6C`. |
| 5   | El logo en Inicio duplicaba el anuncio "Dosia" (imagen + título).                                       | Baja               | En Inicio y en los encabezados el logo es decorativo (`accessibilityLabel={null}`); el título "Dosia" se anuncia una sola vez como encabezado.                                                                 |

## 3. Roles, etiquetas y anuncios (criterios 1.3.1, 4.1.2 y 4.1.3)

| Componente                  | Rol                            | Etiqueta o estado                                 | Verificado por test |
| --------------------------- | ------------------------------ | ------------------------------------------------- | ------------------- |
| `Button`                    | `button`                       | `accessibilityLabel` = texto; `disabled` y `busy` | ✅                  |
| `TabBar`                    | `tablist` → `tab`              | Nombre de la pestaña; `selected`                  | ✅                  |
| `AppText` (títulos)         | `header`                       | Texto                                             | ✅                  |
| `StatusBanner` ámbar y rojo | `alert`                        | Se anuncia solo (`polite` / `assertive`)          | ✅                  |
| `StatusBanner` verde        | —                              | No interrumpe                                     | ✅                  |
| `Logo`                      | `image` ("Dosia") o decorativo | —                                                 | ✅                  |
| Volver (cuidador)           | `button`                       | "Volver al inicio"                                | ✅                  |

## 4. Tamaños (criterios 1.4.4 y 2.5.5)

- Texto: mínimo 18 px y cuerpo de 22 px. Se respeta el tamaño de letra del sistema hasta 2× (`MAX_FONT_SCALE`).
- Botones grandes: 80 dp de alto. Resto de elementos tocables: mínimo 56 dp, con `hitSlop` en el enlace "Volver".
- Todas las pantallas del alcance usan scroll (`ScreenContainer`), así que el contenido no se corta con letra grande.

## 5. Pruebas manuales con lector de pantalla

> Las tiene que hacer una persona en un teléfono real. Marca cada casilla al probarla y anota lo que encuentres.

**Android · TalkBack** (Ajustes → Accesibilidad → TalkBack)

- [ ] Inicio: se lee "Dosia, encabezado", luego la frase, luego "Comenzar, botón" y "Soy cuidador/a, botón".
- [ ] Al tocar dos veces "Comenzar" se abren las pestañas (o el login si no hay sesión).
- [ ] Barra de pestañas: cada pestaña se anuncia con su nombre y si está seleccionada.
- [ ] Al cambiar de pestaña, el foco va al contenido nuevo.
- [ ] Cuidador: "Volver al inicio, botón" funciona.
- [ ] Con letra del sistema al máximo, nada se corta ni se solapa en Inicio, pestañas y cuidador.

**iOS · VoiceOver** (Ajustes → Accesibilidad → VoiceOver), si hay un iPhone disponible

- [ ] Los mismos puntos que en Android.

| Fecha | Dispositivo | Lector | Resultado y observaciones |
| ----- | ----------- | ------ | ------------------------- |
|       |             |        |                           |
