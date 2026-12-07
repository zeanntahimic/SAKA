/**
 * Search and filter crops (UC2, wireframe wf_03), with the Saved tab (UC3). Used by guests and farmers.
 * The search runs on the crop list saved on the phone (src/lib/cropLibrary.ts), so it also works offline.
 */
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Pressable, View } from 'react-native';

import { recordUsage } from '@/lib/usage';
import { useSavedCrops } from '@/state/savedCrops';
import { useSession } from '@/state/session';
import { useCropLibrary } from '@/lib/cropLibrary';
import {
  CROP_TYPES,
  HARVEST_TIMES,
  NO_FILTERS,
  nameSuggestions,
  normalize,
  searchCrops,
  type CropFilters,
} from '@/lib/cropSearch';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { CropCard } from './CropCard';
import { FilterDropdown, FilterRow } from './FilterDropdown';
import { OfflineBanner } from './OfflineBanner';
import { SavedCropsList } from './SavedCropsList';
import { SegmentedControl } from './SegmentedControl';
import { TextField } from './TextField';
import { colors, minTouchSize, radius, spacing } from './theme';
import { cropTypeKey, harvestTimeKey } from '@/i18n/keys';

/** Wait this long after the last key press before counting a search that found nothing. */
const NO_RESULT_DELAY_MS = 1500;

export function CropSearch({ onOpenCrop }: { onOpenCrop: (cropId: number) => void }) {
  const { t } = useTranslation();
  const { role } = useSession();
  const saved = useSavedCrops();
  const [tab, setTab] = useState<'all' | 'saved'>('all');
  const library = useCropLibrary();
  const [text, setText] = useState('');
  const [filters, setFilters] = useState<CropFilters>(NO_FILTERS);

  const results = useMemo(() => searchCrops(library.crops, text, filters), [library.crops, text, filters]);
  const suggestions = useMemo(() => nameSuggestions(library.crops, text), [library.crops, text]);
  const hasFilters = filters.season !== null || filters.cropType !== null || filters.harvestTime !== null;

  // "Nothing found." is recorded (anonymously, with the search text) for the usage statistics.
  const searchText = normalize(text);
  const nothingFound = !library.loading && library.crops.length > 0 && results.length === 0;
  useEffect(() => {
    if (!nothingFound || !searchText) return;
    const timer = setTimeout(
      () => recordUsage({ event_type: 'search no results', search_text: searchText }),
      NO_RESULT_DELAY_MS,
    );
    return () => clearTimeout(timer);
  }, [nothingFound, searchText]);

  function setFilter<K extends keyof CropFilters>(key: K, value: CropFilters[K]) {
    setFilters((current) => ({ ...current, [key]: value }));
  }

  const tabs = (
    <SegmentedControl
      accessibilityLabel={t('tabs.crops')}
      options={[
        { value: 'all', label: t('saved.allCrops') },
        {
          value: 'saved',
          label: role === 'guest' ? t('saved.savedTabGuest') : t('saved.savedTab', { count: saved.items.length }),
        },
      ]}
      selected={tab}
      onChange={setTab}
    />
  );

  if (tab === 'saved') {
    return (
      <View style={{ gap: spacing.md }}>
        {tabs}
        <SavedCropsList onOpenCrop={onOpenCrop} />
      </View>
    );
  }

  return (
    <View style={{ gap: spacing.md }}>
      {tabs}
      <View style={{ gap: spacing.xs }}>
        <TextField
          label={t('crops.searchLabel')}
          placeholder={t('crops.searchPlaceholder')}
          value={text}
          onChangeText={setText}
          autoCorrect={false}
          autoCapitalize="none"
          returnKeyType="search"
          clearButtonMode="while-editing"
        />
        {suggestions.length > 0 ? (
          <View accessibilityLabel={t('crops.suggestions')} style={{ gap: 2 }}>
            {suggestions.map((name) => (
              <Pressable
                key={name}
                accessibilityRole="button"
                onPress={() => setText(name)}
                style={({ pressed }) => [
                  {
                    minHeight: minTouchSize - 8,
                    justifyContent: 'center',
                    paddingHorizontal: spacing.md,
                    borderRadius: radius,
                    backgroundColor: pressed ? colors.primarySoft : colors.surface,
                  },
                ]}>
                <AppText>{name}</AppText>
              </Pressable>
            ))}
          </View>
        ) : null}
      </View>

      <FilterRow>
        <FilterDropdown
          title={t('crops.season')}
          options={(['Rainy', 'Dry'] as const).map((value) => ({ value, label: t(`crops.seasonFilter.${value}`) }))}
          selected={filters.season}
          onChange={(value) => setFilter('season', value)}
        />
        <FilterDropdown
          title={t('search.type')}
          options={CROP_TYPES.map((value) => ({ value, label: t(cropTypeKey[value]) }))}
          selected={filters.cropType}
          onChange={(value) => setFilter('cropType', value)}
        />
        <FilterDropdown
          title={t('search.harvestTime')}
          options={HARVEST_TIMES.map((value) => ({ value, label: t(harvestTimeKey[value]) }))}
          selected={filters.harvestTime}
          onChange={(value) => setFilter('harvestTime', value)}
        />
      </FilterRow>
      {hasFilters ? (
        <BigButton variant="link" label={t('common.clearAll')} onPress={() => setFilters(NO_FILTERS)} />
      ) : null}

      {library.offline && library.lastUpdated ? (
        <OfflineBanner text={t('crops.offline', { date: library.lastUpdated.toLocaleDateString() })} />
      ) : null}

      {library.loading ? (
        <AppText muted>{t('crops.loading')}</AppText>
      ) : library.offline && !library.lastUpdated ? (
        <>
          <OfflineBanner text={t('crops.offlineNeverLoaded')} />
          <BigButton variant="secondary" label={t('common.tryAgain')} onPress={library.refresh} />
        </>
      ) : results.length === 0 ? (
        <AppText variant="heading" accessibilityLiveRegion="polite" style={{ textAlign: 'center' }}>
          {t('search.nothingFound')}
        </AppText>
      ) : (
        <>
          <AppText variant="small" muted accessibilityLiveRegion="polite">
            {t('crops.count', { count: results.length })}
          </AppText>
          {results.map((crop) => (
            <CropCard key={crop.crop_id} crop={crop} onPress={() => onOpenCrop(crop.crop_id)} />
          ))}
        </>
      )}
    </View>
  );
}
