/** "‹ Title" at the top of screens opened from another screen (e.g. Planting date). */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { AppText } from './AppText';
import { minTouchSize, spacing } from './theme';

export function BackHeader({ title }: { title: string }) {
  const { t } = useTranslation();
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.sm }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t('common.back')}
        onPress={() => router.back()}
        style={{ minWidth: minTouchSize, minHeight: minTouchSize, justifyContent: 'center' }}>
        <AppText variant="title">‹</AppText>
      </Pressable>
      <AppText variant="heading" accessibilityRole="header">
        {title}
      </AppText>
    </View>
  );
}
