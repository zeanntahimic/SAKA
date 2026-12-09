/**
 * Admin crop database (UC6, wireframe wf_11): every crop, hidden ones too, with search and
 * All / Visible / Hidden filters. Tapping a crop opens Edit; "+ Add crop" opens an empty form.
 * Read straight from Supabase (RLS lets Active admins see hidden crops); changes go through the backend.
 * Each row has a Delete button (wf_11, asks first: wf_11a); Delete is also on the Edit screen.
 * Each row also shows how many My Crops it is in ("In 3 My Crops": such a crop cannot be deleted,
 * only hidden) and a Hide / Unhide button (wf_11). Backend: GET /crops/in-my-crops, POST /crops/{id}/visibility.
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Pressable, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { ChoiceChips } from '@/components/ChoiceChips';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { Tag } from '@/components/Tag';
import { TextField } from '@/components/TextField';
import { cardShadow, colors, minTouchSize, radii, spacing } from '@/components/theme';
import { apiGet, apiPost } from '@/lib/api';
import { askToDeleteCrop } from '@/lib/cropDelete';
import { normalize, type Crop } from '@/lib/cropSearch';
import { supabase } from '@/lib/supabase';

type Filter = 'all' | 'visible' | 'hidden';

export default function AdminCropDatabaseScreen() {
  const { t } = useTranslation();
  const [crops, setCrops] = useState<Crop[] | null>(null);
  const [offline, setOffline] = useState(false);
  const [filter, setFilter] = useState<Filter>('all');
  const [text, setText] = useState('');
  const [inMyCrops, setInMyCrops] = useState<Record<string, number>>({});
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(() => {
    Promise.resolve(supabase.from('crops').select('*').order('name_english')).then(({ data, error }) => {
      setOffline(!!error);
      if (!error) setCrops((data ?? []) as Crop[]);
    });
    apiGet<Record<string, number>>('/crops/in-my-crops').then(setInMyCrops, () => undefined);
  }, []);

  async function setHidden(crop: Crop, isHidden: boolean) {
    setBusyId(crop.crop_id);
    try {
      await apiPost(`/crops/${crop.crop_id}/visibility`, { is_hidden: isHidden });
      load();
    } catch {
      Alert.alert(t('common.needsInternet'));
    } finally {
      setBusyId(null);
    }
  }
  useFocusEffect(load);

  const all = crops ?? [];
  const hiddenCount = all.filter((crop) => crop.is_hidden).length;
  const search = normalize(text);
  const shown = all
    .filter((crop) => filter === 'all' || (filter === 'hidden') === crop.is_hidden)
    .filter(
      (crop) =>
        !search ||
        [crop.name_english, crop.name_filipino, crop.name_cebuano, ...(crop.local_names ?? [])].some((name) =>
          normalize(name).includes(search),
        ),
    );

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <Tag label={t('admin.badge')} tone="beige" />
        <AppText variant="title" accessibilityRole="header">
          {t('admin.cropDatabase')}
        </AppText>
        {/* Admins also use the farmer features (My Crops, Calendar, AI Planner, Suggest a Crop). */}
        <BigButton variant="secondary" label={t('admin.farmerView')} onPress={() => router.navigate('/farmer/home')} />
        <TextField
          label={t('crops.searchLabel')}
          placeholder={t('admin.searchCrops')}
          value={text}
          onChangeText={setText}
          autoCorrect={false}
          autoCapitalize="none"
        />
        <ChoiceChips
          accessibilityLabel={t('admin.filter')}
          options={[
            { value: 'all', label: t('admin.filters.all', { count: all.length }) },
            { value: 'visible', label: t('admin.filters.visible', { count: all.length - hiddenCount }) },
            { value: 'hidden', label: t('admin.filters.hidden', { count: hiddenCount }) },
          ]}
          selected={filter}
          onChange={setFilter}
        />

        {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}

        {crops === null && !offline ? (
          <AppText muted>{t('crops.loading')}</AppText>
        ) : crops !== null && shown.length === 0 ? (
          <AppText variant="heading" style={{ textAlign: 'center' }}>
            {t('search.nothingFound')}
          </AppText>
        ) : (
          shown.map((crop) => (
            <Pressable
              key={crop.crop_id}
              accessibilityRole="button"
              accessibilityHint={t('admin.editHint')}
              onPress={() =>
                router.push({ pathname: '/admin/crop-database/[cropId]', params: { cropId: String(crop.crop_id) } })
              }
              style={styles.row}>
              <View style={{ flex: 1, gap: 2 }}>
                <AppText style={{ fontWeight: '700' }}>{crop.name_english}</AppText>
                <AppText variant="small" muted>
                  {`${crop.name_filipino} · ${crop.name_cebuano}`}
                </AppText>
                {inMyCrops[crop.crop_id] ? (
                  <AppText variant="small" style={{ color: colors.primaryDark, fontWeight: '600' }}>
                    {t('admin.inMyCropsCount', { count: inMyCrops[crop.crop_id] })}
                  </AppText>
                ) : null}
              </View>
              <View style={{ alignItems: 'flex-end', gap: spacing.xs }}>
                <Tag
                  label={crop.is_hidden ? t('admin.hidden') : t('admin.visible')}
                  tone={crop.is_hidden ? 'beige' : 'green'}
                />
                <View style={{ flexDirection: 'row', gap: spacing.xs }}>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`${crop.is_hidden ? t('admin.unhide') : t('admin.hide')} ${crop.name_english}`}
                  disabled={busyId === crop.crop_id}
                  onPress={() => void setHidden(crop, !crop.is_hidden)}
                  style={({ pressed }) => [styles.smallButton, pressed && { opacity: 0.6 }]}>
                  <AppText variant="small" style={{ color: colors.primaryDark, fontWeight: '700' }}>
                    {crop.is_hidden ? t('admin.unhide') : t('admin.hide')}
                  </AppText>
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`${t('common.delete')} ${crop.name_english}`}
                  onPress={() => askToDeleteCrop(t, crop, load)}
                  style={({ pressed }) => [styles.deleteButton, pressed && { opacity: 0.6 }]}>
                  <AppText variant="small" style={{ color: colors.error, fontWeight: '700' }}>
                    {t('common.delete')}
                  </AppText>
                </Pressable>
                </View>
              </View>
            </Pressable>
          ))
        )}
      </Screen>
      <View style={styles.bottom}>
        <BigButton
          label={t('admin.addCrop')}
          onPress={() => router.push({ pathname: '/admin/crop-database/[cropId]', params: { cropId: 'new' } })}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  deleteButton: {
    minHeight: minTouchSize,
    minWidth: minTouchSize,
    paddingHorizontal: spacing.md,
    justifyContent: 'center',
    alignItems: 'center',
    borderRadius: radii.card,
    borderWidth: 1,
    borderColor: colors.error,
  },
  smallButton: {
    minHeight: minTouchSize,
    minWidth: minTouchSize,
    paddingHorizontal: spacing.md,
    justifyContent: 'center',
    alignItems: 'center',
    borderRadius: radii.card,
    borderWidth: 1,
    borderColor: colors.primary,
  },
  bottom: { padding: spacing.md, backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.border },
});
