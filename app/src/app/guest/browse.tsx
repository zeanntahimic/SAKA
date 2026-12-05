/** Guests can search and view crops without an account (UC2, built in a later step). */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { BigButton } from '@/components/BigButton';
import { PlaceholderScreen } from '@/components/PlaceholderScreen';

export default function GuestBrowseScreen() {
  const { t } = useTranslation();
  return (
    <PlaceholderScreen title={t('tabs.crops')}>
      <BigButton variant="secondary" label={t('login.logInOrSignUp')} onPress={() => router.back()} />
    </PlaceholderScreen>
  );
}
