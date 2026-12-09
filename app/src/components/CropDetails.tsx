/**
 * Crop details (UC2, wireframe wf_04): names, best season, days to harvest, ideal temperature,
 * planting season start and how to grow. Read from the crop list saved on the phone, so it works offline.
 *
 * Save / Saved (UC3) is at the top right.
 * "I planted this" (UC4) is at the bottom.
 * Planting check (UC9) is under the facts. Added later: "Get a plan" (UC8).
 */
import { router } from 'expo-router';
import { Image } from 'expo-image';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { savedCrop } from '@/lib/cropLibrary';
import { cropPhotoUrl } from '@/lib/cropPhoto';
import type { Crop } from '@/lib/cropSearch';
import { cropName } from '@/lib/cropText';
import { supabase } from '@/lib/supabase';
import { recordUsage } from '@/lib/usage';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { PlantedButton } from './PlantedButton';
import { PlantingCheckCard } from './PlantingCheckCard';
import { PlanButton } from './PlanButton';
import { SaveButton } from './SaveButton';
import { cardShadow, colors, headerGradient, minTouchSize, radii, radius, spacing } from './theme';

export function CropDetails({ cropId }: { cropId: number }) {
  const { t } = useTranslation();
  const { language } = useSettings();
  const [crop, setCrop] = useState<Crop | null | undefined>(() => savedCrop(cropId) ?? undefined);

  useEffect(() => {
    recordUsage({ event_type: 'crop view', crop_id: cropId });
    if (crop !== undefined) return;
    // Not in the copy on the phone: ask the database (needs internet).
    supabase
      .from('crops')
      .select('*')
      .eq('crop_id', cropId)
      .eq('is_hidden', false)
      .maybeSingle()
      .then(({ data }) => setCrop((data as Crop | null) ?? null));
    // Run once per crop opened.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cropId]);

  const back = (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={t('common.back')}
      onPress={() => router.back()}
      style={styles.backButton}>
      <AppText style={{ color: colors.onPrimary, fontWeight: '700' }}>{'‹ ' + t('common.back')}</AppText>
    </Pressable>
  );

  if (!crop) {
    return (
      <SafeAreaView style={[styles.safeArea, { backgroundColor: colors.primaryDark }]} edges={['top']}>
        <View style={styles.header}>{back}</View>
        <View style={styles.body}>
          <AppText muted>{crop === null ? t('crop.notAvailableNow') : t('crops.loading')}</AppText>
        </View>
      </SafeAreaView>
    );
  }

  const name = cropName(crop, language);
  const others =
    language === 'Cebu-Bisaya'
      ? t('crops.otherNamesCeb', { english: crop.name_english, filipino: crop.name_filipino })
      : t('crops.otherNames', { filipino: crop.name_filipino, cebuano: crop.name_cebuano });
  const hasTemp = crop.ideal_temp_min !== null && crop.ideal_temp_max !== null;
  const photo = cropPhotoUrl(crop.photo);
  // Each language shows only its own description; a Cebuano user sees no card until it is translated.
  const description = language === 'Cebu-Bisaya' ? crop.description_cebuano : crop.description_english;

  return (
    <SafeAreaView style={[styles.safeArea, { backgroundColor: colors.primaryDark }]} edges={['top']}>
      <ScrollView style={{ backgroundColor: colors.background }} contentContainerStyle={{ flexGrow: 1 }}>
        <View style={styles.header}>
          <View style={styles.topRow}>
            {back}
            <SaveButton cropId={crop.crop_id} />
          </View>
          <AppText variant="title" accessibilityRole="header" style={{ color: colors.onPrimary }}>
            {name}
          </AppText>
          <AppText variant="small" style={{ color: colors.onPrimary }}>
            {others}
          </AppText>
          {crop.local_names?.length ? (
            <AppText variant="small" style={{ color: colors.onPrimary }}>
              {t('crops.localNames', { names: crop.local_names.join(', ') })}
            </AppText>
          ) : null}
        </View>

        <View style={styles.body}>
          {photo ? (
            <Image
              source={photo}
              style={styles.photo}
              contentFit="cover"
              cachePolicy="disk"
              accessibilityLabel={t('crop.photoOf', { crop: name })}
            />
          ) : null}
          <View style={styles.facts}>
            <Fact value={t(`crops.bestSeasonValue.${crop.best_season}`)} label={t('crop.bestSeason')} />
            <Fact value={t('common.days', { count: crop.days_to_harvest })} label={t('crops.toHarvest')} />
            <Fact
              value={
                hasTemp
                  ? t('crops.tempRange', { min: crop.ideal_temp_min, max: crop.ideal_temp_max })
                  : t('crops.notSet')
              }
              label={t('crops.idealTemp')}
            />
          </View>

          <PlantingCheckCard crop={crop} />

          <PlanButton cropId={crop.crop_id} />

          <View style={styles.card}>
            <AppText>
              {t('crops.plantingStarts', { month: t(`months.${crop.planting_season_start - 1}`) })}
            </AppText>
          </View>

          {description ? (
            <View style={styles.card}>
              <AppText variant="heading">{t('crops.howToGrow')}</AppText>
              <AppText>{description}</AppText>
            </View>
          ) : null}

          {crop.photo_source ? (
            <AppText variant="small" muted>
              {t('crop.photoSource', { source: crop.photo_source })}
            </AppText>
          ) : null}
        </View>
      </ScrollView>
      <PlantedButton cropId={crop.crop_id} />
    </SafeAreaView>
  );
}

function Fact({ value, label }: { value: string; label: string }) {
  return (
    <View style={styles.fact} accessible accessibilityLabel={`${label}: ${value}`}>
      <AppText style={{ fontWeight: '700' }}>{value}</AppText>
      <AppText variant="small" muted>
        {label}
      </AppText>
    </View>
  );
}

const styles = StyleSheet.create({
  safeArea: { flex: 1 },
  header: {
    backgroundImage: headerGradient,
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.lg,
    gap: spacing.xs,
  },
  backButton: { minHeight: minTouchSize, justifyContent: 'center', alignSelf: 'flex-start' },
  topRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  body: { flex: 1, padding: spacing.md, gap: spacing.md, backgroundColor: colors.background },
  facts: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  photo: { width: '100%', aspectRatio: 4 / 3, borderRadius: radii.card, backgroundColor: colors.primarySoft },
  fact: {
    flexGrow: 1,
    flexBasis: '30%',
    padding: spacing.sm + 4,
    borderRadius: radius,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
    gap: 2,
  },
  card: { padding: spacing.md, borderRadius: radii.card,
    boxShadow: cardShadow, backgroundColor: colors.surface, gap: spacing.xs },
});
