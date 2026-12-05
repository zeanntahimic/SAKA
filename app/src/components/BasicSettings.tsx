/** Language, Text size and Log out, shared by the farmer and admin Settings screens. */
import { useTranslation } from 'react-i18next';
import { Alert, View } from 'react-native';

import { useSession } from '@/state/session';
import { useSettings } from '@/state/settings';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { ChoiceChips } from './ChoiceChips';
import { spacing } from './theme';

export function BasicSettings() {
  const { t } = useTranslation();
  const { language, setLanguage, textSize, setTextSize } = useSettings();
  const { logOut } = useSession();

  // Log out asks first (CLAUDE.md section 5, Settings > Account).
  function confirmLogOut() {
    Alert.alert(t('settings.logOutConfirmTitle'), t('settings.logOutConfirmBody'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('settings.logOut'), style: 'destructive', onPress: () => void logOut() },
    ]);
  }

  return (
    <View style={{ gap: spacing.lg }}>
      <View style={{ gap: spacing.sm }}>
        <AppText variant="heading">{t('settings.language')}</AppText>
        <ChoiceChips
          accessibilityLabel={t('settings.language')}
          options={[
            { value: 'English', label: t('language.english') },
            { value: 'Cebu-Bisaya', label: t('language.cebuano') },
          ]}
          selected={language}
          onChange={setLanguage}
        />
      </View>

      <View style={{ gap: spacing.sm }}>
        <AppText variant="heading">{t('settings.textSize')}</AppText>
        <ChoiceChips
          accessibilityLabel={t('settings.textSize')}
          options={[
            { value: 'Normal', label: t('settings.textNormal') },
            { value: 'Large', label: t('settings.textLarge') },
          ]}
          selected={textSize}
          onChange={setTextSize}
        />
      </View>

      <BigButton variant="secondary" label={t('settings.logOut')} onPress={confirmLogOut} />
    </View>
  );
}
