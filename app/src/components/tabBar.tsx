/**
 * Shared look of the bottom tab bar (farmer and admin tabs).
 * We use Expo Router's JavaScript tabs (not NativeTabs) because on Android in Expo Go
 * the native tab bar rode up on top of the keyboard and could not be hidden.
 * `tabBarHideOnKeyboard` hides the bar while the keyboard is open.
 */
import { SymbolView, type SymbolViewProps } from 'expo-symbols';
import type { TabsScreenOptions } from 'expo-router/js-tabs';
import type { ColorValue } from 'react-native';

import { colors } from './theme';

export const tabScreenOptions: TabsScreenOptions = {
  headerShown: false,
  tabBarHideOnKeyboard: true,
  tabBarActiveTintColor: colors.primary,
  tabBarInactiveTintColor: colors.textMuted,
  tabBarStyle: { backgroundColor: colors.surface, borderTopColor: colors.border },
  tabBarLabelStyle: { fontSize: 13 },
};

/** Tab icon: SF Symbol on iPhone, Material Symbol on Android. */
export function tabIcon(name: SymbolViewProps['name']) {
  return function TabIcon({ color, size }: { color: ColorValue; size: number }) {
    return <SymbolView name={name} size={size} tintColor={color} />;
  };
}
