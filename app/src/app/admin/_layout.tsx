/**
 * Admin tabs (wireframes: Crops, Requests, Stats, Settings).
 * Requests (UC7) and Stats (UC16) are added after the MVP.
 */
import { NativeTabs } from 'expo-router/native-tabs';
import { useTranslation } from 'react-i18next';

import { colors } from '@/components/theme';

export default function AdminTabs() {
  const { t } = useTranslation();
  return (
    <NativeTabs backgroundColor={colors.background} labelStyle={{ selected: { color: colors.text } }}>
      <NativeTabs.Trigger name="crop-database">
        <NativeTabs.Trigger.Label>{t('tabs.crops')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="leaf.fill" md="grass" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="settings">
        <NativeTabs.Trigger.Label>{t('tabs.settings')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="gearshape.fill" md="settings" />
      </NativeTabs.Trigger>
    </NativeTabs>
  );
}
