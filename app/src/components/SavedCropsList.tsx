/**
 * The Saved tab of the Crops screen (UC3, wireframe wf_03 "Saved (4)").
 * Each saved crop opens its details and has "Remove". Hidden crops stay, marked "No longer available".
 */
import { useTranslation } from 'react-i18next';
import { Alert, StyleSheet, View } from 'react-native';

import { cropName } from '@/lib/cropText';
import { useSavedCrops } from '@/state/savedCrops';
import { useSession } from '@/state/session';
import { useSettings } from '@/state/settings';

import { AccountPromptPanel } from './AccountPrompt';
import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { CropCard } from './CropCard';
import { OfflineBanner } from './OfflineBanner';
import { Tag } from './Tag';
import { cardShadow, colors, radii, spacing } from './theme';

export function SavedCropsList({ onOpenCrop }: { onOpenCrop: (cropId: number) => void }) {
  const { t } = useTranslation();
  const { role } = useSession();
  const { language } = useSettings();
  const saved = useSavedCrops();

  if (role === 'guest') return <AccountPromptPanel feature="savedCrops" />;

  async function remove(cropId: number) {
    const result = await saved.unsave(cropId);
    if (result === 'offline') Alert.alert(t('common.needsInternet'));
    if (result === 'failed') Alert.alert(t('saved.removeFailed'));
  }

  return (
    <View style={{ gap: spacing.md }}>
      {saved.offline && saved.lastUpdated ? (
        <OfflineBanner text={t('saved.offline', { date: saved.lastUpdated.toLocaleDateString() })} />
      ) : null}

      {saved.loading ? (
        <AppText muted>{t('crops.loading')}</AppText>
      ) : saved.items.length === 0 ? (
        <AppText muted style={{ textAlign: 'center' }}>
          {t('saved.emptyWithHint')}
        </AppText>
      ) : (
        saved.items.map((item) => {
          const available = item.crop !== null && !item.crop.is_hidden;
          return (
            <View key={item.saved_id} style={{ gap: spacing.xs }}>
              {available && item.crop ? (
                <CropCard crop={item.crop} onPress={() => onOpenCrop(item.crop_id)} />
              ) : (
                // Hidden by an admin: still saved, but it cannot be opened (CLAUDE.md "Hidden crops").
                <View style={styles.unavailable} accessible>
                  <AppText variant="heading" muted>
                    {item.crop ? cropName(item.crop, language) : '—'}
                  </AppText>
                  <Tag label={t('crop.notAvailable')} tone="beige" />
                </View>
              )}
              <View style={styles.removeRow}>
                <BigButton variant="link" label={t('common.remove')} onPress={() => remove(item.crop_id)} />
              </View>
            </View>
          );
        })
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  unavailable: {
    padding: spacing.md,
    gap: spacing.xs,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
    alignItems: 'flex-start',
    opacity: 0.8,
  },
  removeRow: { alignItems: 'flex-end', marginTop: -spacing.sm },
});
