/**
 * Settings > Account > Edit profile (admins only, UC13): name, office or organization, position and
 * PRC number (optional). Saving notifies every Master Admin (backend: PATCH /settings/profile).
 */
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { ApiError, apiPatch } from '@/lib/api';
import { supabase } from '@/lib/supabase';
import { useSession } from '@/state/session';

import { AppText } from '../AppText';
import { BackHeader } from '../BackHeader';
import { BigButton } from '../BigButton';
import { ErrorText } from '../ErrorText';
import { Screen } from '../Screen';
import { TextField } from '../TextField';

type Profile = { first_name: string; last_name: string; office_or_organization: string; position: string; prc_number: string };
const EMPTY: Profile = { first_name: '', last_name: '', office_or_organization: '', position: '', prc_number: '' };

export function ProfileSettings() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.resolve(
      supabase
        .from('users')
        .select('first_name, last_name, office_or_organization, position, prc_number')
        .eq('user_id', userId ?? '')
        .maybeSingle(),
    ).then(({ data }) => {
      const row = (data ?? {}) as Partial<Record<keyof Profile, string | null>>;
      setProfile(Object.fromEntries(Object.keys(EMPTY).map((key) => [key, row[key as keyof Profile] ?? ''])) as Profile);
    });
  }, [userId]);

  if (!profile) {
    return (
      <Screen>
        <BackHeader title={t('settings.editProfile')} />
        <AppText muted>{t('common.loading')}</AppText>
      </Screen>
    );
  }

  const set = (key: keyof Profile) => (value: string) => setProfile({ ...profile, [key]: value });
  const missing = !profile.first_name.trim() || !profile.last_name.trim() || !profile.office_or_organization.trim() || !profile.position.trim();

  async function save() {
    if (missing) {
      setError(t('settings.profileMissing'));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await apiPatch('/settings/profile', { ...profile!, prc_number: profile!.prc_number.trim() || null });
      Alert.alert(t('settings.profileSaved'), undefined, [{ text: t('common.ok'), onPress: () => router.back() }]);
    } catch (problem) {
      setError(problem instanceof ApiError && problem.code !== 'network' ? problem.message : t('common.needsInternet'));
    }
    setBusy(false);
  }

  return (
    <Screen>
      <BackHeader title={t('settings.editProfile')} />
      <TextField label={t('adminSignup.firstName')} value={profile.first_name} onChangeText={set('first_name')} />
      <TextField label={t('adminSignup.lastName')} value={profile.last_name} onChangeText={set('last_name')} />
      <TextField label={t('adminSignup.office')} value={profile.office_or_organization} onChangeText={set('office_or_organization')} />
      <TextField label={t('adminSignup.position')} value={profile.position} onChangeText={set('position')} />
      <TextField label={t('adminSignup.prc')} value={profile.prc_number} onChangeText={set('prc_number')} />
      <AppText variant="small" muted>
        {t('settings.profileNote')}
      </AppText>
      {error ? <ErrorText text={error} /> : null}
      <BigButton label={busy ? t('auth.pleaseWait') : t('common.save')} onPress={save} disabled={busy} />
    </Screen>
  );
}
