/**
 * "Did you harvest [crop]? It will be removed from My Crops in N days" with Harvested / Keep Tracking
 * (CLAUDE.md "Auto-clear"; wireframe wf_05 top box). Shown 23 days after the harvest date.
 */
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { colors, radii, spacing } from './theme';

type Props = {
  cropName: string;
  daysLeft: number;
  busy: boolean;
  onHarvested: () => void;
  onKeepTracking: () => void;
};

export function AutoClearNotice({ cropName, daysLeft, busy, onHarvested, onKeepTracking }: Props) {
  const { t } = useTranslation();
  return (
    <View
      accessibilityRole="alert"
      style={{
        padding: spacing.md,
        gap: spacing.sm,
        borderRadius: radii.card,
        borderWidth: 1,
        borderColor: colors.warningSoft,
        backgroundColor: colors.notice,
      }}>
      <AppText variant="heading">{t('myCrops.autoClearTitle', { crop: cropName })}</AppText>
      <AppText>{t('myCrops.autoClearBody', { count: daysLeft })}</AppText>
      <View style={{ flexDirection: 'row', gap: spacing.sm }}>
        <View style={{ flex: 1 }}>
          <BigButton label={t('myCrops.harvested')} onPress={onHarvested} disabled={busy} />
        </View>
        <View style={{ flex: 1 }}>
          <BigButton variant="secondary" label={t('myCrops.keepTracking')} onPress={onKeepTracking} disabled={busy} />
        </View>
      </View>
    </View>
  );
}
