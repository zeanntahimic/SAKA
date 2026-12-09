/** Settings (UC13, wireframe wf_09): the shared settings list, opening this role's pages,
 * and "Farmer view" (admins also use every farmer feature, CLAUDE.md section 4). */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/Screen';
import { SettingsMenu } from '@/components/SettingsMenu';
import { NavRow, RowGroup } from '@/components/SettingsRows';

export default function SettingsScreen() {
  const { t } = useTranslation();
  return (
    <Screen title={t('settings.title')}>
      <RowGroup>
        <NavRow label={t('admin.farmerView')} onPress={() => router.navigate('/farmer/home')} />
      </RowGroup>
      <SettingsMenu base="/admin/settings" />
    </Screen>
  );
}
