/** Guests can search and view crops without an account (UC2, wireframe wf_03).
 * The first time on this phone, the guest Quick Tour starts here (UC15). */
import { router } from 'expo-router';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';

import { BigButton } from '@/components/BigButton';
import { CropSearch } from '@/components/CropSearch';
import { Screen } from '@/components/Screen';
import { guestTourSeen, useTour } from '@/state/tour';

export default function GuestBrowseScreen() {
  const { t } = useTranslation();
  const { start } = useTour();
  useEffect(() => {
    if (!guestTourSeen()) start('guest');
  }, [start]);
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
