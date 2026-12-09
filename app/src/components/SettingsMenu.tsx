/**
 * The Settings screen for farmers and admins (UC13, wireframe wf_09). One screen, in the order from
 * CLAUDE.md: Notifications, SMS Alerts, My Location, Offline Library, Language, Text Size, Account,
 * then Terms, Privacy Policy and Help. `base` is the role's settings folder ("/farmer/settings" or
 * "/admin/settings"), so the same rows open that role's pages.
 *
 * Notifications is one switch (team decision 8 Dec 2026, instead of one per type): it turns every
 * push notification type of this role on or off together, saved right away. SMS Alerts (UC10) opens its own page; admins also get
 * "Test SMS" to check the SMS gateway.
 */
import { router, useFocusEffect, type Href } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { apiGet, apiPatch } from '@/lib/api';
import { supabase } from '@/lib/supabase';
import { useSession } from '@/state/session';

import { AppText } from './AppText';
import { BasicSettings } from './BasicSettings';
import { NavRow, RowGroup, SectionLabel, ToggleRow } from './SettingsRows';
import type { SmsSubscription } from './settings/SmsSettings';
import { colors, radii, spacing } from './theme';

type NotificationType =
  | 'harvest_reminders'
  | 'weather_alerts'
  | 'planting_season_updates'
  | 'new_crop_alerts'
  | 'suggestion_results'
  | 'admin_crop_changes'
  | 'admin_undone_changes'
  | 'admin_new_suggestions';

/** Farmer types, then the admin-only ones (CLAUDE.md "Notifications"), with the team's labels. */
const FARMER_TYPES: [NotificationType, string][] = [
  ['weather_alerts', 'settings.notif.weatherAlerts'],
  ['harvest_reminders', 'settings.notif.harvestReminders'],
  ['planting_season_updates', 'settings.notif.plantingSeason'],
  ['new_crop_alerts', 'settings.notif.newCrops'],
  ['suggestion_results', 'settings.notif.suggestionResults'],
];
const ADMIN_TYPES: [NotificationType, string][] = [
  ['admin_crop_changes', 'settings.notif.adminCropChanges'],
  ['admin_undone_changes', 'settings.notif.adminUndone'],
  ['admin_new_suggestions', 'settings.notif.adminSuggestions'],
];

type Account = {
  phone_number: string;
  first_name: string | null;
  last_name: string | null;
  locations: { province: string; city_municipality: string } | null;
};

export function SettingsMenu({ base }: { base: '/farmer/settings' | '/admin/settings' }) {
  const { t } = useTranslation();
  const { userId, role } = useSession();
  const [account, setAccount] = useState<Account | null>(null);
  const [toggles, setToggles] = useState<Partial<Record<NotificationType, boolean>>>({});
  const [sms, setSms] = useState<SmsSubscription | null>(null);
  const [demoMode, setDemoMode] = useState(false); // the backend has demo routes only when DEMO_MODE=true
  const types = role === 'admin' ? [...FARMER_TYPES, ...ADMIN_TYPES] : FARMER_TYPES;

  // Read again each time Settings is shown (e.g. after changing the location).
  useFocusEffect(
    useCallback(() => {
      if (!userId) return;
      Promise.resolve(
        supabase
          .from('users')
          .select('phone_number, first_name, last_name, locations(province, city_municipality)')
          .eq('user_id', userId)
          .maybeSingle(),
      ).then(({ data }) => data && setAccount(data as unknown as Account));
      Promise.resolve(supabase.from('notification_settings').select('*').eq('user_id', userId).maybeSingle()).then(
        ({ data }) => setToggles((data ?? {}) as Partial<Record<NotificationType, boolean>>),
      );
      apiGet<SmsSubscription>('/sms/subscription').then(setSms, () => setSms(null));
      if (role === 'admin') apiGet('/demo/status').then(() => setDemoMode(true), () => setDemoMode(false));
    }, [userId, role]),
  );

  /** Saved right away; if it fails, the switch goes back and the user is told. */
  /** One switch for every type of this role. On = every type on (a type turned off earlier counts as off). */
  const allOn = types.every(([type]) => toggles[type] ?? true);
  function toggleAll(value: boolean) {
    const before = toggles;
    const changes = Object.fromEntries(types.map(([type]) => [type, value])) as Partial<Record<NotificationType, boolean>>;
    setToggles((current) => ({ ...current, ...changes }));
    apiPatch('/settings/notifications', changes).catch(() => {
      setToggles(before);
      Alert.alert(t('common.errorGeneric'));
    });
  }

  const name = [account?.first_name, account?.last_name].filter(Boolean).join(' ');
  const place = account?.locations ? `${account.locations.city_municipality}, ${account.locations.province}` : undefined;
  const go = (page: string) => router.push(`${base}/${page}` as Href);
  const isAdminFolder = base === '/admin/settings';

  return (
    <View style={{ gap: spacing.sm }}>
      {account ? (
        <View style={{ padding: spacing.md, borderRadius: radii.card, backgroundColor: colors.surface, gap: 2 }}>
          {name ? <AppText style={{ fontWeight: '700' }}>{name}</AppText> : null}
          <AppText variant={name ? 'small' : 'body'} muted={!!name} style={!name ? { fontWeight: '700' } : undefined}>
            {`+${account.phone_number.replace(/^\+/, '')} · ${role === 'admin' ? t('settings.roleAdmin') : t('settings.roleFarmer')}`}
          </AppText>
        </View>
      ) : null}

      <SectionLabel text={t('settings.notifications')} />
      <RowGroup>
        <ToggleRow
          label={t('settings.notif.all')}
          detail={t(role === 'admin' ? 'settings.notif.allDetailAdmin' : 'settings.notif.allDetail')}
          value={allOn}
          onChange={toggleAll}
        />
        <NavRow
          label={t('settings.smsAlerts')}
          detail={sms ? (sms.subscribed ? t('settings.sms.on', { phone: sms.phone_number ?? '' }) : t('settings.sms.off')) : undefined}
          onPress={() => go('sms')}
        />
        {/* By folder, not role: an admin in Farmer view opens the farmer settings, which have no admin pages. */}
        {isAdminFolder ? <NavRow label={t('settings.smsTest')} onPress={() => go('sms-test')} /> : null}
        {isAdminFolder && demoMode ? <NavRow label={t('settings.demo')} onPress={() => go('demo')} /> : null}
      </RowGroup>

      <SectionLabel text={t('settings.sectionApp')} />
      <RowGroup>
        <NavRow label={t('settings.myLocation')} detail={place} onPress={() => go('location')} />
        {!isAdminFolder ? <NavRow label={t('settings.offlineLibrary')} onPress={() => go('offline')} /> : null}
      </RowGroup>

      <BasicSettings />

      <SectionLabel text={t('settings.account')} />
      <RowGroup>
        <NavRow label={t('settings.account')} detail={t('settings.accountDetail')} onPress={() => go('account')} />
      </RowGroup>

      <SectionLabel text={t('settings.sectionHelp')} />
      <InfoRows />
    </View>
  );
}

/** Terms of Service, Privacy Policy and Help: the same pages for every role, guests too. */
export function InfoRows() {
  const { t } = useTranslation();
  const open = (page: 'terms' | 'privacy' | 'help') => router.push({ pathname: '/info/[page]', params: { page } });
  return (
    <RowGroup>
      <NavRow label={t('settings.terms')} onPress={() => open('terms')} />
      <NavRow label={t('settings.privacy')} onPress={() => open('privacy')} />
      <NavRow label={t('settings.help')} onPress={() => open('help')} />
    </RowGroup>
  );
}
