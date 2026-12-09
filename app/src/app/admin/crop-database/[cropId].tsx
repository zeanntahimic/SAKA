/**
 * Add or edit a crop (UC6, wireframe wf_19). cropId "new" = Add crop.
 * Also used by "Approve and add" on a crop request (UC7, route admin/requests/add).
 * Fields follow the labs (CLAUDE.md "Crops"), not the wireframe's min/max days: one days_to_harvest.
 * The backend checks everything (backend/business/crops.py) and names the wrong fields; they are
 * highlighted here. If another admin saved the crop first, the latest version is loaded to review.
 * "Delete crop" (edit only) asks first (wf_11a); a crop in a farmer's My Crops cannot be deleted.
 * Photo (JPG or PNG, up to 2 MB, with its source): chosen with expo-image-picker and sent after the crop is
 * saved (PUT /crops/{id}/photo); "Remove photo" takes it off (DELETE). Old files stay in Storage for Undo.
 */
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Switch, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { SelectField } from '@/components/SelectField';
import { FieldLabel, TextField } from '@/components/TextField';
import { colors, radii, spacing } from '@/components/theme';
import { ApiError, apiDelete, apiPatch, apiPost, apiPut } from '@/lib/api';
import { askToDeleteCrop } from '@/lib/cropDelete';
import { cropPhotoUrl } from '@/lib/cropPhoto';
import { CROP_TYPES, type Crop, type CropType, type Season } from '@/lib/cropSearch';
import { supabase } from '@/lib/supabase';
import { cropTypeKey } from '@/i18n/keys';

const PHOTO_MAX_BYTES = 2 * 1024 * 1024; // CLAUDE.md: JPG/PNG up to 2 MB

type Form = {
  name_english: string;
  name_filipino: string;
  name_cebuano: string;
  local_names: string; // comma separated on screen
  crop_type: CropType | '';
  best_season: Season | '';
  planting_season_start: string; // '1'..'12'
  days_to_harvest: string;
  ideal_temp_min: string;
  ideal_temp_max: string;
  max_rainfall: string;
  description_english: string;
  description_cebuano: string;
  show_to_farmers: boolean;
};

const EMPTY: Form = {
  name_english: '',
  name_filipino: '',
  name_cebuano: '',
  local_names: '',
  crop_type: '',
  best_season: '',
  planting_season_start: '',
  days_to_harvest: '',
  ideal_temp_min: '',
  ideal_temp_max: '',
  max_rainfall: '',
  description_english: '',
  description_cebuano: '',
  show_to_farmers: true,
};

function toForm(crop: Crop): Form {
  const text = (value: number | null) => (value === null || value === undefined ? '' : String(value));
  return {
    name_english: crop.name_english,
    name_filipino: crop.name_filipino,
    name_cebuano: crop.name_cebuano,
    local_names: (crop.local_names ?? []).join(', '),
    crop_type: crop.crop_type,
    best_season: crop.best_season,
    planting_season_start: String(crop.planting_season_start),
    days_to_harvest: String(crop.days_to_harvest),
    ideal_temp_min: text(crop.ideal_temp_min),
    ideal_temp_max: text(crop.ideal_temp_max),
    max_rainfall: text(crop.max_rainfall),
    description_english: crop.description_english ?? '',
    description_cebuano: crop.description_cebuano ?? '',
    show_to_farmers: !crop.is_hidden,
  };
}

/** Empty -> null, otherwise a number (or NaN, which the backend refuses as "invalid"). */
function numberOrNull(value: string): number | null {
  const trimmed = value.trim().replace(',', '.');
  return trimmed === '' ? null : Number(trimmed);
}

function toBody(form: Form) {
  return {
    name_english: form.name_english,
    name_filipino: form.name_filipino,
    name_cebuano: form.name_cebuano,
    local_names: form.local_names.split(',').map((name) => name.trim()).filter(Boolean),
    description_english: form.description_english,
    description_cebuano: form.description_cebuano,
    crop_type: form.crop_type || null,
    best_season: form.best_season || null,
    planting_season_start: numberOrNull(form.planting_season_start),
    days_to_harvest: numberOrNull(form.days_to_harvest),
    ideal_temp_min: numberOrNull(form.ideal_temp_min),
    ideal_temp_max: numberOrNull(form.ideal_temp_max),
    max_rainfall: numberOrNull(form.max_rainfall),
    is_hidden: !form.show_to_farmers,
  };
}

export default function EditCropScreen() {
  const { t } = useTranslation();
  // Also opened as admin/requests/add ("Approve and add", UC7): no cropId, the suggested name and the
  // suggestions it answers come as params; they are approved when the crop is saved.
  const { cropId, name, suggestionIds } = useLocalSearchParams<{ cropId?: string; name?: string; suggestionIds?: string }>();
  const isNew = cropId === 'new' || cropId === undefined;
  const fromSuggestion = (suggestionIds ?? '').split(',').map(Number).filter((id) => id > 0);
  const [form, setForm] = useState<Form>(name ? { ...EMPTY, name_english: name } : EMPTY);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [loading, setLoading] = useState(!isNew);
  const [busy, setBusy] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  // Photo: the saved file name and source, a newly chosen picture, or "Remove photo".
  const [photo, setPhoto] = useState<string | null>(null);
  const [savedSource, setSavedSource] = useState('');
  const [photoSource, setPhotoSource] = useState('');
  const [picked, setPicked] = useState<{ uri: string; base64: string } | null>(null);
  const [removePhoto, setRemovePhoto] = useState(false);

  useEffect(() => {
    if (isNew) return;
    Promise.resolve(supabase.from('crops').select('*').eq('crop_id', Number(cropId)).maybeSingle()).then(
      ({ data }) => {
        if (data) {
          setForm(toForm(data as Crop));
          setLastUpdated((data as Crop).last_updated);
          setPhoto((data as Crop).photo);
          setSavedSource((data as Crop).photo_source ?? '');
          setPhotoSource((data as Crop).photo_source ?? '');
        }
        setLoading(false);
      },
    );
  }, [cropId, isNew]);

  function set<K extends keyof Form>(key: K, value: Form[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  /** The message under a field, if the backend named it. */
  function fieldError(field: string): string | null {
    const problem = fieldErrors[field];
    return problem ? t(`admin.fieldError.${problem}`, { defaultValue: t('admin.fieldError.invalid') }) : null;
  }

  /** Choose a picture from the phone (cropped to 4:3, made smaller as JPG). */
  async function choosePhoto() {
    setFieldErrors((current) => ({ ...current, photo: '' }));
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsEditing: true,
      aspect: [4, 3],
      quality: 0.7,
      base64: true,
    });
    if (result.canceled) return;
    const asset = result.assets[0];
    if (!asset?.base64) return setFieldErrors((current) => ({ ...current, photo: 'invalid_type' }));
    if ((asset.base64.length * 3) / 4 > PHOTO_MAX_BYTES) return setFieldErrors((current) => ({ ...current, photo: 'too_big' }));
    setPicked({ uri: asset.uri, base64: asset.base64 });
    setRemovePhoto(false);
  }

  /** After the crop is saved: send the new photo / source, or remove the photo. */
  async function savePhoto(id: number | string) {
    if (removePhoto) {
      if (photo) await apiDelete(`/crops/${id}/photo`);
      return;
    }
    const sourceChanged = photoSource.trim() !== savedSource.trim();
    if (!picked && !(photo && sourceChanged)) return;
    await apiPut(`/crops/${id}/photo`, { image_base64: picked?.base64 ?? null, photo_source: photoSource });
  }

  async function save() {
    setBusy(true);
    setError(null);
    setFieldErrors({});
    try {
      // A picture needs its source (who took it / the license): check before saving anything.
      if (picked && !photoSource.trim()) {
        setFieldErrors({ photo_source: 'required' });
        setError(t('admin.fieldsToFix'));
        setBusy(false);
        return;
      }
      let id: number | string = cropId!;
      if (isNew) {
        const added = await apiPost<{ crop: Crop }>('/crops', { ...toBody(form), suggestion_ids: fromSuggestion });
        id = added.crop.crop_id;
      } else {
        await apiPatch(`/crops/${cropId}`, { ...toBody(form), last_updated: lastUpdated });
      }
      try {
        await savePhoto(id);
      } catch (problem) {
        // The crop itself is saved; only the photo failed.
        Alert.alert(t('admin.photoNotSaved'), problem instanceof ApiError && problem.code === 'network' ? t('common.needsInternet') : undefined);
      }
      router.back();
      return;
    } catch (problem) {
      if (!(problem instanceof ApiError)) {
        setError(t('errors.unknown'));
      } else if (problem.code === 'network') {
        setError(t('common.needsInternet'));
      } else if (problem.code === 'changed_by_other') {
        // Two admins editing: show the latest version to review (CLAUDE.md "Crops").
        const latest = problem.details.crop as Crop;
        setForm(toForm(latest));
        setLastUpdated(latest.last_updated);
        Alert.alert(problem.message);
      } else if (problem.code === 'already_reviewed') {
        setError(t('admin.alreadyReviewed')); // another admin rejected or approved the suggestion first
      } else {
        setFieldErrors((problem.details.fields as Record<string, string>) ?? {});
        setError(problem.message); // "Crop already exists." or "Please check the highlighted details."
      }
    }
    setBusy(false);
  }

  function confirmDelete() {
    askToDeleteCrop(t, { crop_id: cropId!, name_english: form.name_english }, () => router.back());
  }

  const photoPreview = removePhoto ? null : (picked?.uri ?? cropPhotoUrl(photo));
  const months = Array.from({ length: 12 }, (_, index) => ({ value: String(index + 1), label: t(`months.${index}`) }));

  if (loading) {
    return (
      <Screen>
        <BackHeader title={t('admin.editCrop')} />
        <AppText muted>{t('crops.loading')}</AppText>
      </Screen>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <BackHeader title={isNew ? t('admin.addCrop') : t('admin.editCrop')} />
        {fromSuggestion.length > 0 ? <AppText muted>{t('admin.approvingSuggestion', { crop: name ?? '' })}</AppText> : null}

        <TextField label={t('admin.field.name_english')} value={form.name_english} onChangeText={(v) => set('name_english', v)} error={fieldError('name_english')} />
        <TextField label={t('admin.field.name_filipino')} value={form.name_filipino} onChangeText={(v) => set('name_filipino', v)} error={fieldError('name_filipino')} />
        <TextField label={t('admin.field.name_cebuano')} value={form.name_cebuano} onChangeText={(v) => set('name_cebuano', v)} error={fieldError('name_cebuano')} />
        <TextField
          label={t('admin.field.local_names')}
          placeholder={t('admin.localNamesHint')}
          value={form.local_names}
          onChangeText={(v) => set('local_names', v)}
        />

        <View style={{ gap: spacing.xs }}>
          <FieldLabel text={t('search.type')} />
          <ChoiceChips
            accessibilityLabel={t('search.type')}
            options={CROP_TYPES.map((value) => ({ value, label: t(cropTypeKey[value]) }))}
            selected={form.crop_type}
            onChange={(value) => set('crop_type', value)}
          />
          {fieldError('crop_type') ? <ErrorText text={fieldError('crop_type')!} /> : null}
        </View>

        <View style={{ gap: spacing.xs }}>
          <FieldLabel text={t('crop.bestSeason')} />
          <ChoiceChips
            accessibilityLabel={t('crop.bestSeason')}
            options={(['Rainy', 'Dry', 'Both'] as const).map((value) => ({ value, label: t(`crops.bestSeasonValue.${value}`) }))}
            selected={form.best_season}
            onChange={(value) => set('best_season', value)}
          />
          {fieldError('best_season') ? <ErrorText text={fieldError('best_season')!} /> : null}
        </View>

        <View style={{ gap: spacing.xs }}>
          <SelectField
            label={t('crop.plantingStarts')}
            placeholder={t('admin.chooseMonth')}
            options={months}
            selected={form.planting_season_start || null}
            onChange={(value) => set('planting_season_start', value)}
            cancelLabel={t('common.cancel')}
          />
          {fieldError('planting_season_start') ? <ErrorText text={fieldError('planting_season_start')!} /> : null}
        </View>

        <TextField
          label={t('admin.field.daysToHarvest')}
          keyboardType="number-pad"
          value={form.days_to_harvest}
          onChangeText={(v) => set('days_to_harvest', v)}
          error={fieldError('days_to_harvest')}
        />
        <View style={{ flexDirection: 'row', gap: spacing.sm }}>
          <View style={{ flex: 1 }}>
            <TextField label={t('admin.field.ideal_temp_min')} keyboardType="decimal-pad" value={form.ideal_temp_min} onChangeText={(v) => set('ideal_temp_min', v)} error={fieldError('ideal_temp_min')} />
          </View>
          <View style={{ flex: 1 }}>
            <TextField label={t('admin.field.ideal_temp_max')} keyboardType="decimal-pad" value={form.ideal_temp_max} onChangeText={(v) => set('ideal_temp_max', v)} error={fieldError('ideal_temp_max')} />
          </View>
        </View>
        <TextField
          label={t('admin.field.max_rainfall')}
          keyboardType="decimal-pad"
          value={form.max_rainfall}
          onChangeText={(v) => set('max_rainfall', v)}
          error={fieldError('max_rainfall')}
        />
        <TextField
          label={t('admin.field.description_english')}
          multiline
          value={form.description_english}
          onChangeText={(v) => set('description_english', v)}
          style={{ minHeight: 96, textAlignVertical: 'top' }}
        />
        <TextField
          label={t('admin.field.description_cebuano')}
          multiline
          value={form.description_cebuano}
          onChangeText={(v) => set('description_cebuano', v)}
          style={{ minHeight: 96, textAlignVertical: 'top' }}
        />

        <View style={{ gap: spacing.xs }}>
          <FieldLabel text={t('admin.field.photo')} />
          {photoPreview ? (
            <Image
              source={{ uri: photoPreview }}
              style={{ width: '100%', aspectRatio: 4 / 3, borderRadius: radii.input, backgroundColor: colors.border }}
              contentFit="cover"
              accessibilityLabel={t('crop.photoOf', { crop: form.name_english })}
            />
          ) : (
            <AppText variant="small" muted>
              {t('admin.noPhoto')}
            </AppText>
          )}
          {fieldErrors.photo ? <ErrorText text={t(`admin.photoError.${fieldErrors.photo}`, { defaultValue: t('admin.fieldError.invalid') })} /> : null}
          <BigButton variant="secondary" label={photoPreview ? t('admin.changePhoto') : t('admin.choosePhoto')} onPress={choosePhoto} disabled={busy} />
          {photoPreview ? (
            <BigButton
              variant="link"
              label={t('admin.removePhoto')}
              onPress={() => {
                setPicked(null);
                setRemovePhoto(true);
              }}
              disabled={busy}
            />
          ) : null}
          {photoPreview ? (
            <TextField
              label={t('admin.field.photoSource')}
              placeholder={t('admin.photoSourceHint')}
              value={photoSource}
              onChangeText={setPhotoSource}
              error={fieldError('photo_source')}
            />
          ) : null}
        </View>

        <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.md }}>
          <View style={{ flex: 1 }}>
            <AppText style={{ fontWeight: '700' }}>{t('admin.showToFarmers')}</AppText>
            <AppText variant="small" muted>
              {t('admin.hiddenNote')}
            </AppText>
          </View>
          <Switch
            accessibilityLabel={t('admin.showToFarmers')}
            value={form.show_to_farmers}
            onValueChange={(value) => set('show_to_farmers', value)}
            trackColor={{ true: colors.primary, false: colors.border }}
          />
        </View>

        {error ? <ErrorText text={error} /> : null}
      </Screen>

      {/* Always visible: Save, and Delete when editing a crop that already exists. */}
      <SafeAreaView
        edges={['bottom']}
        style={{ flexDirection: 'row', gap: spacing.sm, padding: spacing.md, backgroundColor: colors.surface }}>
        {!isNew ? (
          <View style={{ flex: 1 }}>
            <BigButton label={t('admin.deleteCrop')} variant="secondary" onPress={confirmDelete} disabled={busy} />
          </View>
        ) : null}
        <View style={{ flex: 1 }}>
          <BigButton label={busy ? t('auth.pleaseWait') : t('admin.saveCrop')} onPress={save} disabled={busy} />
        </View>
      </SafeAreaView>
    </View>
  );
}
