import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, StyleSheet, View } from 'react-native';

import { borderWidth, colors, radius, spacing, touch } from '../theme';
import { AppText } from './AppText';

/** Tamaño de los iconos de pestaña (Figma: 30 px). */
export const TAB_ICON_SIZE = 30;

/**
 * Tope de escalado de las etiquetas (DOS-50): con letra al 200 % "Pastillero" no cabe en un
 * tercio de la pantalla y se cortaba. Hasta 1.5× crece normal; si aún no cabe, se ajusta sin bajar de 18 px.
 */
export const TAB_LABEL_MAX_SCALE = 1.5;

/**
 * Barra inferior de pestañas (DOS-47), según el componente "Barra de pestañas" de Figma:
 * - Fondo blanco con borde superior de 2 px #E3E9E7.
 * - Icono + etiqueta en cada pestaña (18 px).
 * - Pestaña activa: píldora #DDEFEC, icono y texto primario en negrita.
 * - Inactivas: #4A5A6C.
 *
 * El icono de cada pestaña se define con `tabBarIcon` en `app/(tabs)/_layout.tsx`.
 */
export function TabBar({ state, descriptors, emitter, navigateToTab, insets }: BottomTabBarProps) {
  return (
    <View
      role="tablist"
      style={[styles.bar, { paddingBottom: Math.max(insets.bottom, spacing.md) + spacing.xs }]}
      testID="tab-bar"
    >
      {state.routes.map((route, index) => {
        const focused = index === state.index;
        const { options } = descriptors[route.key];
        const label = options.title ?? route.name;
        const color = focused ? colors.primary : colors.textSecondary;

        const onPress = () => {
          const event = emitter.emit({ type: 'tabPress', target: route.key, canPreventDefault: true });
          if (!focused && !event.defaultPrevented) navigateToTab(route.key);
        };

        return (
          <Pressable
            key={route.key}
            onPress={onPress}
            onLongPress={() => emitter.emit({ type: 'tabLongPress', target: route.key })}
            accessibilityRole="tab"
            accessibilityLabel={options.tabBarAccessibilityLabel ?? label}
            accessibilityState={{ selected: focused }}
            testID={options.tabBarButtonTestID ?? `tab-${route.name}`}
            style={({ pressed }) => [styles.item, focused && styles.itemActive, pressed && styles.pressed]}
          >
            {options.tabBarIcon?.({ focused, color, size: TAB_ICON_SIZE })}
            <AppText
              variant={focused ? 'smallBold' : 'small'}
              color={color}
              align="center"
              numberOfLines={1}
              maxFontSizeMultiplier={TAB_LABEL_MAX_SCALE}
              adjustsFontSizeToFit
              minimumFontScale={0.75}
            >
              {label}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row',
    gap: spacing.xxs,
    paddingTop: spacing.sm,
    paddingHorizontal: spacing.xs,
    backgroundColor: colors.surface,
    borderTopWidth: borderWidth.thin,
    borderTopColor: colors.border,
  },
  item: {
    flex: 1,
    minHeight: touch.min + 12,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.xxs,
    paddingVertical: spacing.xs,
    paddingHorizontal: spacing.xxs,
    borderRadius: radius.md,
  },
  itemActive: { backgroundColor: colors.primarySoft },
  pressed: { opacity: 0.8 },
});
