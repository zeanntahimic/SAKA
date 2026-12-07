/**
 * Admin tabs (wireframes: Crops, Requests, Stats, Settings).
 * Requests = crop suggestions from farmers (UC7). Stats (UC16) comes later.
 */
import { NativeTabs } from 'expo-router/native-tabs';
import { useTranslation } from 'react-i18next';

import { colors } from '@/components/theme';
import { useKeyboardOpen } from '@/lib/useKeyboardOpen';

export default function AdminTabs() {
  const { t } = useTranslation();
  // Android: hide the tab bar while typing so it stays behind the keyboard.
  const keyboardOpen = useKeyboardOpen();
  console.log("[keyboard] tab layout drawn, hidden =", keyboardOpen); // TEMPORARY debug
  return (
    <NativeTabs
      hidden={keyboardOpen}
      backgroundColor={colors.surface}
      labelStyle={{ selected: { color: colors.primary } }}>
      <NativeTabs.Trigger name="crop-database">
        <NativeTabs.Trigger.Label>{t('tabs.crops')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="leaf.fill" md="grass" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="requests">
        <NativeTabs.Trigger.Label>{t('tabs.requests')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="tray.full.fill" md="inbox" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="settings">
        <NativeTabs.Trigger.Label>{t('nav.settings')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="gearshape.fill" md="settings" />
      </NativeTabs.Trigger>
    </NativeTabs>
  );
}
