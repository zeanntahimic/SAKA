/**
 * Log in / Sign up (wireframes wf_01, wf_01b). For now only the language choice and
 * "Continue as Guest" work; the mobile number and OTP parts are UC1, built next.
 */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { ChoiceChips } from '@/components/ChoiceChips';
import { Screen } from '@/components/Screen';
import { colors, radius, spacing } from '@/components/theme';
import { useSession } from '@/state/session';
import { useSettings } from '@/state/settings';

export default function LoginScreen() {
  const { t } = useTranslation();
  const { language, setLanguage } = useSettings();
  const { setPreviewRole } = useSession();

  return (
    <Screen>
      <View>
        <AppText variant="heading">{t('app.name')}</AppText>
        <AppText variant="small" muted>
          {t('app.subtitle')}
        </AppText>
      </View>
      <AppText variant="title">{t('app.tagline')}</AppText>

      <View style={{ gap: spacing.sm }}>
        <AppText variant="small" muted>
          {t('language.label')}
        </AppText>
        <ChoiceChips
          accessibilityLabel={t('language.label')}
          options={[
            { value: 'English', label: t('language.english') },
            { value: 'Cebu-Bisaya', label: t('language.cebuano') },
          ]}
          selected={language}
          onChange={setLanguage}
        />
      </View>

      <AppText muted>{t('login.comingNext')}</AppText>

      <BigButton variant="link" label={t('login.continueAsGuest')} onPress={() => router.push('/guest/browse')} />

      {/* TEMPORARY: development-only shortcut to see the farmer and admin screens. Remove in UC1. */}
      {__DEV__ ? (
        <View
          style={{
            gap: spacing.sm,
            padding: spacing.md,
            borderRadius: radius,
            borderWidth: 1,
            borderStyle: 'dashed',
            borderColor: colors.borderLight,
          }}>
          <AppText variant="heading">{t('dev.title')}</AppText>
          <AppText variant="small" muted>
            {t('dev.note')}
          </AppText>
          <BigButton variant="secondary" label={t('dev.previewFarmer')} onPress={() => setPreviewRole('farmer')} />
          <BigButton variant="secondary" label={t('dev.previewAdmin')} onPress={() => setPreviewRole('admin')} />
        </View>
      ) : null}
    </Screen>
  );
}
