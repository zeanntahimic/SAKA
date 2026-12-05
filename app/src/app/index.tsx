/**
 * Launch screen (wireframe wf_00): logo, name and tagline, then it moves on to the
 * first screen for the user's role (the log in page for guests).
 */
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
      <View style={styles.logo}>
        <AppText variant="small">LOGO</AppText>
      </View>
      <AppText variant="title">{t('app.name')}</AppText>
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
  logo: {
    width: 120,
    height: 120,
    borderRadius: 60,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: spacing.sm,
  },
  languages: { marginTop: spacing.xl },
});
