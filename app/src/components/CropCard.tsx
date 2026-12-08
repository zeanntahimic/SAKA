/** One crop in the search results (wireframe wf_03): name, other names and type, season and harvest tags. */
import { Image } from 'expo-image';
import { Pressable, StyleSheet, View } from 'react-native';
import { useTranslation } from 'react-i18next';

import { cropPhotoUrl } from '@/lib/cropPhoto';
import type { Crop } from '@/lib/cropSearch';
import { cropName, otherNames } from '@/lib/cropText';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { Tag } from './Tag';
import { cardShadow, colors, minTouchSize, radii, radius, spacing } from './theme';
import { cropTypeKey } from '@/i18n/keys';

export function CropCard({ crop, onPress }: { crop: Crop; onPress: () => void }) {
  const { t } = useTranslation();
  const { language } = useSettings();
  const name = cropName(crop, language);
  const subtitle = [...otherNames(crop, language), t(cropTypeKey[crop.crop_type])].join(' · ');
  const season = t(`crops.bestSeasonValue.${crop.best_season}`);
  const days = t('common.days', { count: crop.days_to_harvest });
  const photo = cropPhotoUrl(crop.photo);

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${name}. ${subtitle}. ${season}. ${days}`}
      onPress={onPress}
      style={({ pressed }) => [styles.card, pressed && { opacity: 0.7 }]}>
      {/* The crop's photo; without one, a green square with the first letter stands in for it. */}
      {photo ? (
        <Image source={photo} style={styles.picture} contentFit="cover" cachePolicy="disk" accessible={false} />
      ) : (
        <View style={styles.picture}>
          <AppText variant="heading" style={{ color: colors.onPrimary }}>
            {name.charAt(0).toUpperCase()}
          </AppText>
        </View>
      )}
      <View style={{ flex: 1, gap: 2 }}>
        <AppText variant="heading">{name}</AppText>
        <AppText variant="small" muted>
          {subtitle}
        </AppText>
        <View style={styles.tags}>
          <Tag label={season} />
          <Tag label={days} tone="beige" />
        </View>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    boxShadow: cardShadow,
    backgroundColor: colors.surface,
  },
  picture: {
    width: 56,
    height: 56,
    borderRadius: radius,
    backgroundColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs, marginTop: spacing.xs },
});
