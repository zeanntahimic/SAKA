/**
 * Language and text size, saved on the phone so they work even for guests
 * (CLAUDE.md: guests can change Language and Text Size).
 * After log in (UC1) these will also be saved to the user's account (users.language, users.text_size).
 */
import 'expo-sqlite/localStorage/install';

import { createContext, useContext, useState, type ReactNode } from 'react';

import i18n, { languageCode, type Language } from '@/i18n';

export type TextSize = 'Normal' | 'Large';

type Settings = {
  language: Language;
  textSize: TextSize;
  setLanguage: (language: Language) => void;
  setTextSize: (size: TextSize) => void;
};

const SettingsContext = createContext<Settings | null>(null);

function readSaved<T extends string>(key: string, allowed: readonly T[], fallback: T): T {
  const saved = localStorage.getItem(key);
  return allowed.includes(saved as T) ? (saved as T) : fallback;
}

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = readSaved<Language>('saka.language', ['English', 'Cebu-Bisaya'], 'English');
    i18n.changeLanguage(languageCode[saved]);
    return saved;
  });
  const [textSize, setTextSizeState] = useState<TextSize>(() =>
    readSaved<TextSize>('saka.textSize', ['Normal', 'Large'], 'Normal'),
  );

  function setLanguage(next: Language) {
    localStorage.setItem('saka.language', next);
    i18n.changeLanguage(languageCode[next]);
    setLanguageState(next);
  }

  function setTextSize(next: TextSize) {
    localStorage.setItem('saka.textSize', next);
    setTextSizeState(next);
  }

  return (
    <SettingsContext.Provider value={{ language, textSize, setLanguage, setTextSize }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings(): Settings {
  const settings = useContext(SettingsContext);
  if (!settings) throw new Error('useSettings must be used inside <SettingsProvider>');
  return settings;
}
