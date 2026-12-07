/** A screen that exists in the navigation but whose use case is not built yet. */
import type { ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

import { AppText } from './AppText';
import { Screen } from './Screen';

export function PlaceholderScreen({ title, children }: { title: string; children?: ReactNode }) {
  const { t } = useTranslation();
  return (
    <Screen title={title}>
      <AppText muted>{t('placeholder.comingSoon')}</AppText>
      {children}
    </Screen>
  );
}
