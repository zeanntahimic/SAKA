/** Settings for guests (UC13): only Language, Text Size, and Terms, Privacy Policy and Help. */
import { useTranslation } from 'react-i18next';

import { BackHeader } from '@/components/BackHeader';
import { BasicSettings } from '@/components/BasicSettings';
import { Screen } from '@/components/Screen';
import { InfoRows } from '@/components/SettingsMenu';
import { SectionLabel } from '@/components/SettingsRows';

export default function GuestSettingsScreen() {
  const { t } = useTranslation();
  return (
    <Screen>
      <BackHeader title={t('settings.title')} />
      <BasicSettings />
      <SectionLabel text={t('settings.sectionHelp')} />
      <InfoRows />
    </Screen>
  );
}
