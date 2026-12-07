/**
 * Language and Text size (UC13). Shown to everyone, guests too. Changes apply right away on this phone;
 * for a logged-in user they are also saved to the account (users.language, users.text_size).
 */
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import type { Language } from '@/i18n';
import { apiPatch } from '@/lib/api';
import { useSession } from '@/state/session';
import { useSettings, type TextSize } from '@/state/settings';

import { AppText } from './AppText';
import { ChoiceChips } from './ChoiceChips';
import { SectionLabel } from './SettingsRows';
import { spacing } from './theme';

export function BasicSettings() {
  const { t } = useTranslation();
  const { language, setLanguage, textSize, setTextSize } = useSettings();
  const { userId } = useSession();

  /** Saved to the account too; if that fails (offline) the phone still uses the new choice. */
  function saveToAccount(fields: { language?: Language; text_size?: TextSize }) {
    if (userId) apiPatch('/settings/preferences', fields).catch(() => undefined);
  }

  return (
    <View style={{ gap: spacing.sm }}>
      <SectionLabel text={t('settings.language')} />
      <ChoiceChips
        accessibilityLabel={t('settings.language')}
        options={[
          { value: 'English', label: t('language.english') },
          { value: 'Cebu-Bisaya', label: t('language.cebuano') },
        ]}
        selected={language}
        onChange={(value) => {
          setLanguage(value);
          saveToAccount({ language: value });
        }}
      />
      <SectionLabel text={t('settings.textSize')} />
      <ChoiceChips
        accessibilityLabel={t('settings.textSize')}
        options={[
          { value: 'Normal', label: t('settings.textNormal') },
          { value: 'Large', label: t('settings.textLarge') },
        ]}
        selected={textSize}
        onChange={(value) => {
          setTextSize(value);
          saveToAccount({ text_size: value });
        }}
      />
      <AppText variant="small" muted>
        {t('settings.textPreview')}
      </AppText>
    </View>
  );
}
