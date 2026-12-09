/**
 * Terms of Service, Privacy Policy and Help (UC13 "The User Views the Terms, Privacy Policy, and Help").
 * Open to everyone, guests too. The team has not written the texts yet (team decision 6 Dec 2026:
 * placeholder pages until then). Help will also hold the FAQs and team contacts.
 * Help has "Replay Quick Tour" (UC15): guests replay the guest tour, farmers the farmer tour, admins the
 * admin tour; the Master Admin has no tour, so no button.
 */
import { useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Screen } from '@/components/Screen';
import { useSession } from '@/state/session';
import { useTour } from '@/state/tour';

const TITLES = { terms: 'settings.terms', privacy: 'settings.privacy', help: 'settings.help' } as const;

export default function InfoPage() {
  const { t } = useTranslation();
  const { page } = useLocalSearchParams<{ page: keyof typeof TITLES }>();
  const { role } = useSession();
  const { start } = useTour();
  const tourRole = role === 'master_admin' ? null : role;
  return (
    <Screen>
      <BackHeader title={t(TITLES[page] ?? 'settings.help')} />
      <AppText muted>{t('settings.textComingSoon')}</AppText>
      {page === 'help' && tourRole ? (
        <BigButton variant="secondary" label={t('settings.replayTour')} onPress={() => start(tourRole, true)} />
      ) : null}
    </Screen>
  );
}
