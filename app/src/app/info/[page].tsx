/**
 * Terms of Service, Privacy Policy and Help (UC13 "The User Views the Terms, Privacy Policy, and Help").
 * Open to everyone, guests too. The team has not written the texts yet (team decision 6 Dec 2026:
 * placeholder pages until then). Help will also hold the FAQs, team contacts and "Replay Quick Tour" (UC15).
 */
import { useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { Screen } from '@/components/Screen';

const TITLES = { terms: 'settings.terms', privacy: 'settings.privacy', help: 'settings.help' } as const;

export default function InfoPage() {
  const { t } = useTranslation();
  const { page } = useLocalSearchParams<{ page: keyof typeof TITLES }>();
  return (
    <Screen>
      <BackHeader title={t(TITLES[page] ?? 'settings.help')} />
      <AppText muted>{t('settings.textComingSoon')}</AppText>
    </Screen>
  );
}
