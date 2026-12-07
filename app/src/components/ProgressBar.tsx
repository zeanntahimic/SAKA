/** A thin bar showing how far a crop has grown (My Crops cards). */
import { View } from 'react-native';

import { colors } from './theme';

export function ProgressBar({ percent, color = colors.primary }: { percent: number; color?: string }) {
  return (
    <View
      accessibilityRole="progressbar"
      accessibilityValue={{ min: 0, max: 100, now: percent }}
      style={{ height: 8, borderRadius: 4, backgroundColor: colors.primarySoft, overflow: 'hidden' }}>
      <View style={{ width: `${percent}%`, height: '100%', borderRadius: 4, backgroundColor: color }} />
    </View>
  );
}
