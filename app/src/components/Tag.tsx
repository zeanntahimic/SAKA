/** A small rounded label on a crop card, like "Rainy and dry" or "55 days". */
import { View } from 'react-native';

import { AppText } from './AppText';
import { colors, spacing } from './theme';

const toneColors = {
  green: colors.primarySoft,
  beige: colors.tag,
  orange: colors.warningSoft,
  red: colors.dangerSoft,
} as const;

export function Tag({ label, tone = 'green' }: { label: string; tone?: keyof typeof toneColors }) {
  return (
    <View
      style={{
        backgroundColor: toneColors[tone],
        alignSelf: 'flex-start',
        borderRadius: 8,
        paddingHorizontal: spacing.sm,
        paddingVertical: 2,
      }}>
      <AppText variant="small" style={{ fontWeight: '700' }}>
        {label}
      </AppText>
    </View>
  );
}
