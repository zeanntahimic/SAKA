/**
 * Launch screen (wireframe wf_00): SAKA logo and tagline, then it moves on to the
 * first screen for the user's role (the log in page for guests).
 */
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { colors, spacing } from '@/components/theme';
import { homeFor, useSession } from '@/state/session';

let launchShown = false; // show the short delay only once per app start

export default function LaunchScreen() {
  const { t } = useTranslation();
  const { ready, role } = useSession();
  const home = homeFor(role);

  useEffect(() => {
    if (!ready || !home) return;
    const timer = setTimeout(() => router.replace(home), launchShown ? 0 : 1200);
    launchShown = true;
    return () => clearTimeout(timer);
  }, [ready, home]);

  return (
    <View style={styles.container}>
      <Image
        source={require('../../assets/brand/saka_logo_green.svg')}
        style={styles.logo}
        contentFit="contain"
        accessible
        accessibilityLabel={t('app.name')}
      />
      <AppText muted>{t('app.tagline')}</AppText>
      <AppText variant="small" muted style={styles.languages}>
        {t('language.english')} · {t('language.cebuano')}
      </AppText>
      {ready && !home ? <AppText muted>{t('masterAdmin.notInMvp')}</AppText> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
    backgroundColor: colors.background,
    padding: spacing.lg,
  },
  logo: { width: 228, height: 68, marginBottom: spacing.sm }, // same shape as the logo file: 221.3 x 66
  languages: { marginTop: spacing.xl },
});
