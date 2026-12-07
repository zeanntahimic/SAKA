/**
 * Farmer tabs (wireframes: Home, Crops, My Crops, Planner, Settings).
 * Planner = AI Planning Assistant (UC8).
 */
import { NativeTabs } from 'expo-router/native-tabs';
import { useTranslation } from 'react-i18next';

import { RejectedSuggestionPopup } from '@/components/RejectedSuggestionPopup';
import { colors } from '@/components/theme';
import { useKeyboardOpen } from '@/lib/useKeyboardOpen';

/** Opening a deeper screen directly (e.g. a crop after log in) still puts Home underneath. */
export const unstable_settings = { anchor: 'home' };

export default function FarmerTabs() {
  const { t } = useTranslation();
  // Android: hide the tab bar while typing so it stays behind the keyboard.
  const keyboardOpen = useKeyboardOpen();
  console.log("[keyboard] tab layout drawn, hidden =", keyboardOpen); // TEMPORARY debug
  return (
    <>
      {/* Rejected crop suggestion: blocks the farmer screens until "Noted!" (UC7). */}
      <RejectedSuggestionPopup />
      <NativeTabs
        hidden={keyboardOpen}
        backgroundColor={colors.surface}
        labelStyle={{ selected: { color: colors.primary } }}>
        <NativeTabs.Trigger name="home">
          <NativeTabs.Trigger.Label>{t('nav.home')}</NativeTabs.Trigger.Label>
          <NativeTabs.Trigger.Icon sf="house.fill" md="home" />
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="crops">
          <NativeTabs.Trigger.Label>{t('tabs.crops')}</NativeTabs.Trigger.Label>
          <NativeTabs.Trigger.Icon sf="leaf.fill" md="grass" />
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="my-crops">
          <NativeTabs.Trigger.Label>{t('nav.myCrops')}</NativeTabs.Trigger.Label>
          <NativeTabs.Trigger.Icon sf="list.bullet" md="potted_plant" />
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="planner">
          <NativeTabs.Trigger.Label>{t('nav.aiPlanner')}</NativeTabs.Trigger.Label>
          <NativeTabs.Trigger.Icon sf="list.bullet.clipboard" md="event_note" />
        </NativeTabs.Trigger>
        <NativeTabs.Trigger name="settings">
          <NativeTabs.Trigger.Label>{t('nav.settings')}</NativeTabs.Trigger.Label>
          <NativeTabs.Trigger.Icon sf="gearshape.fill" md="settings" />
        </NativeTabs.Trigger>
      </NativeTabs>
    </>
  );
}
