/**
 * Master Admin settings: language, text size, Terms / Privacy / Help, and log out (with a confirm).
 * Master Admin notifications cannot be turned off (CLAUDE.md section 4), so there is no switch for them.
 */
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BasicSettings } from '@/components/BasicSettings';
import { Screen } from '@/components/Screen';
import { InfoRows } from '@/components/SettingsMenu';
import { NavRow, SectionLabel } from '@/components/SettingsRows';
import { Tag } from '@/components/Tag';
import { colors } from '@/components/theme';
import { useSession } from '@/state/session';

export default function MasterAdminSettingsScreen() {
  const { t } = useTranslation();
  const { logOut } = useSession();

  function confirmLogOut() {
    Alert.alert(t('settings.logOutConfirmTitle'), t('settings.logOutConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('settings.logOut'), style: 'destructive', onPress: () => void logOut() },
    ]);
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <Tag label={t('masterAdmin.badge')} tone="beige" />
        <AppText variant="title" accessibilityRole="header">
          {t('settings.title')}
        </AppText>
        <BasicSettings />
        <SectionLabel text={t('settings.sectionHelp')} />
        <InfoRows />
        <SectionLabel text={t('settings.account')} />
        <NavRow label={t('settings.logOut')} onPress={confirmLogOut} />
      </Screen>
    </View>
  );
}
