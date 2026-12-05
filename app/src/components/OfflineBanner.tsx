/** The yellow notice shown when the app is using the copy saved on the phone. */
import { View } from 'react-native';

import { AppText } from './AppText';
import { colors, radius, spacing } from './theme';

export function OfflineBanner({ text }: { text: string }) {
  return (
    <View
      accessibilityRole="alert"
      style={{ backgroundColor: colors.notice, borderRadius: radius, padding: spacing.sm + 4 }}>
      <AppText variant="small">{text}</AppText>
    </View>
  );
}
