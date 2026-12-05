/**
 * Translations. Every word on screen comes from en.json (English) or ceb.json (Cebu-Bisaya).
 * The files are the team's translation files (6 Dec 2026), plus the texts the screens needed that
 * they did not have. Notes: docs/translations/I18N_NOTES.md; review sheet for a native speaker:
 * docs/translations/cebuano_review.csv. A key missing from ceb.json falls back to English.
 * Add every new key to BOTH files. Values from the database/backend -> keys: ./keys.ts.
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
