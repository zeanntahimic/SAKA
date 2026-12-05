/**
 * Translations. Every word on screen comes from en.json (English) or ceb.json (Cebu-Bisaya).
 * ceb.json has the same keys as en.json (6 Dec 2026). Its Cebuano must be checked by a native
 * speaker on the team: docs/translations/cebuano_review_app.csv. Any key missing from ceb.json
 * falls back to English. Add every new key to BOTH files.
 *
 * In a screen:  const { t } = useTranslation();  ...  t('tabs.home')
 */
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import ceb from './ceb.json';
import en from './en.json';

/** The values stored in users.language, and the matching translation file. */
export type Language = 'English' | 'Cebu-Bisaya';
export const languageCode: Record<Language, string> = { English: 'en', 'Cebu-Bisaya': 'ceb' };

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ceb: { translation: ceb } },
  lng: 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already protects the text
});

export default i18n;
