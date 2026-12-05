/** A white rounded card with a soft shadow (the design's main container). */
import type { ReactNode } from 'react';
import { View, type StyleProp, type ViewStyle } from 'react-native';

import { cardShadow, colors, radii, spacing } from './theme';

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View
      style={[
        { backgroundColor: colors.surface, borderRadius: radii.card, padding: spacing.md + 2, gap: spacing.md, boxShadow: cardShadow },
        style,
      ]}>
      {children}
    </View>
  );
}
