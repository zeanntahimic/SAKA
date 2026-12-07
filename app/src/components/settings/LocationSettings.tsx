/**
 * Settings > My Location (UC13 "The User Changes Their Location"): province, then city/municipality,
 * from the same list as sign-up. After saving, forecasts, storm and season alerts and the Crop Calendar
 * seasons use the new place (backend: PATCH /settings/location).
 */
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { ApiError, apiPatch } from '@/lib/api';
import { supabase } from '@/lib/supabase';
import { useSession } from '@/state/session';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { ErrorText } from '../ErrorText';
import { Screen } from '../Screen';
import { SelectField } from '../SelectField';
import { spacing } from '../theme';

type Location = { psgc_code: string; province: string; city_municipality: string };

export function LocationSettings() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [locations, setLocations] = useState<Location[] | null>(null);
  const [province, setProvince] = useState<string | null>(null);
  const [psgcCode, setPsgcCode] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      supabase.from('locations').select('psgc_code, province, city_municipality').order('city_municipality'),
      supabase.from('users').select('psgc_code').eq('user_id', userId ?? '').maybeSingle(),
    ]).then(([list, me]) => {
      if (list.error) {
        setError(t('common.needsInternet'));
        return;
      }
      const rows = (list.data ?? []) as Location[];
      setLocations(rows);
      const current = rows.find((row) => row.psgc_code === me.data?.psgc_code);
      setProvince(current?.province ?? (new Set(rows.map((row) => row.province)).size === 1 ? rows[0]?.province ?? null : null));
      setPsgcCode(current?.psgc_code ?? null);
    });
  }, [userId, t]);

  const provinces = useMemo(() => [...new Set((locations ?? []).map((row) => row.province))], [locations]);
  const cities = (locations ?? []).filter((row) => row.province === province);

  async function save() {
    if (!psgcCode) {
      setError(t('settings.chooseCity'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await apiPatch('/settings/location', { psgc_code: psgcCode });
      Alert.alert(t('settings.locationChanged'), undefined, [{ text: t('common.ok'), onPress: () => router.back() }]);
    } catch (problem) {
      setError(problem instanceof ApiError && problem.code !== 'network' ? problem.message : t('common.needsInternet'));
    }
    setBusy(false);
  }

  return (
    <Screen>
      <BackHeader title={t('settings.myLocation')} />
      <AppText muted>{t('settings.locationHint')}</AppText>
      {locations === null && !error ? <AppText muted>{t('auth.loadingLocations')}</AppText> : null}
      {locations ? (
        <View style={{ gap: spacing.sm }}>
          <SelectField
            label={t('signup.province')}
            placeholder={t('signup.province')}
            cancelLabel={t('common.cancel')}
            options={provinces.map((name) => ({ value: name, label: name }))}
            selected={province}
            onChange={(name) => {
              setProvince(name);
              setPsgcCode(null);
            }}
          />
          <SelectField
            label={t('signup.cityMunicipality')}
            placeholder={t('signup.cityMunicipality')}
            cancelLabel={t('common.cancel')}
            options={cities.map((row) => ({ value: row.psgc_code, label: row.city_municipality }))}
            selected={psgcCode}
            onChange={setPsgcCode}
            disabled={!province}
          />
        </View>
      ) : null}
      {error ? <ErrorText text={error} /> : null}
      <BigButton label={busy ? t('auth.pleaseWait') : t('common.save')} onPress={save} disabled={busy || !locations} />
    </Screen>
  );
}
