/** Settings (UC13, wireframe wf_09): the shared settings list, opening this role's pages. */
import { useTranslation } from 'react-i18next';

import { Screen } from '@/components/Screen';
import { SettingsMenu } from '@/components/SettingsMenu';

export default function SettingsScreen() {
  const { t } = useTranslation();
  return (
    <Screen title={t('settings.title')}>
      <SettingsMenu base="/farmer/settings" />
    </Screen>
  );
}
