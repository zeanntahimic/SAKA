/**
 * Settings > Account (UC13 "The User Manages Their Account"):
 *  - Change phone number: comes later (team decision 6 Dec 2026), so the row is shown but cannot be opened yet.
 *  - Edit profile (admins only; the Master Admin is notified).
 *  - Log out (asks first; clears the offline library and saved lists from the phone).
 *  - Delete account (asks first and explains what is deleted; past actions stay only as anonymous totals).
 */
import { router, type Href } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { apiDelete } from '@/lib/api';
import { useSession } from '@/state/session';

import { BackHeader } from '../BackHeader';
import { Screen } from '../Screen';
import { NavRow, RowGroup } from '../SettingsRows';

export function AccountSettings({ base }: { base: '/farmer/settings' | '/admin/settings' }) {
  const { t } = useTranslation();
  const { role, logOut } = useSession();
  const [busy, setBusy] = useState(false);

  function confirmLogOut() {
    Alert.alert(t('settings.logOutConfirmTitle'), t('settings.logOutConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('settings.logOut'), style: 'destructive', onPress: () => void logOut() },
    ]);
  }

  function confirmDelete() {
    Alert.alert(t('settings.deleteAccount'), t('settings.deleteConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('settings.deleteAccount'),
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          try {
            await apiDelete('/settings/account');
            await logOut(); // the account is gone: clear this phone and go back to the log in page
          } catch {
            setBusy(false);
            Alert.alert(t('common.needsInternet'));
          }
        },
      },
    ]);
  }

  return (
    <Screen>
      <BackHeader title={t('settings.account')} />
      <RowGroup>
        <NavRow label={t('settings.changeNumber')} detail={t('settings.comingLater')} disabled onPress={() => undefined} />
        {role === 'admin' ? <NavRow label={t('settings.editProfile')} onPress={() => router.push(`${base}/profile` as Href)} /> : null}
        <NavRow label={t('settings.logOut')} onPress={confirmLogOut} disabled={busy} />
        <NavRow label={t('settings.deleteAccount')} onPress={confirmDelete} disabled={busy} danger />
      </RowGroup>
    </Screen>
  );
}
