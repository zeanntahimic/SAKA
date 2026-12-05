/** Settings (UC13, wireframe wf_09). The MVP has Language and Text size; the rest comes later. */
import { useTranslation } from 'react-i18next';

import { BasicSettings } from '@/components/BasicSettings';
import { Screen } from '@/components/Screen';

export default function SettingsScreen() {
  const { t } = useTranslation();
  return (
    <Screen title={t('settings.title')}>
      <BasicSettings />
    </Screen>
  );
}
