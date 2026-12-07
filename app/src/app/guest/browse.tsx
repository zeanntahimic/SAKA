/** Guests can search and view crops without an account (UC2, wireframe wf_03). */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { BigButton } from '@/components/BigButton';
import { CropSearch } from '@/components/CropSearch';
import { Screen } from '@/components/Screen';

export default function GuestBrowseScreen() {
  const { t } = useTranslation();
  return (
    <Screen title={t('tabs.crops')}>
      <BigButton variant="secondary" label={t('login.logInOrSignUp')} onPress={() => router.back()} />
      <BigButton variant="secondary" label={t('nav.settings')} onPress={() => router.push('/guest/settings')} />
      <CropSearch
        onOpenCrop={(cropId) => router.push({ pathname: '/guest/crop/[id]', params: { id: String(cropId) } })}
      />
    </Screen>
  );
}
