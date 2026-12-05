/**
 * Farmer tabs (wireframes: Home, Crops, My Crops, Planner, Settings).
 * Planner (UC8) is added after the MVP.
 */
import { NativeTabs } from 'expo-router/native-tabs';
import { useTranslation } from 'react-i18next';

import { colors } from '@/components/theme';

/** Opening a deeper screen directly (e.g. a crop after log in) still puts Home underneath. */
export const unstable_settings = { anchor: 'home' };

export default function FarmerTabs() {
  const { t } = useTranslation();
  return (
    <NativeTabs backgroundColor={colors.surface} labelStyle={{ selected: { color: colors.primary } }}>
      <NativeTabs.Trigger name="home">
        <NativeTabs.Trigger.Label>{t('tabs.home')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="house.fill" md="home" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="crops">
        <NativeTabs.Trigger.Label>{t('tabs.crops')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="leaf.fill" md="grass" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="my-crops">
        <NativeTabs.Trigger.Label>{t('tabs.myCrops')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="list.bullet" md="potted_plant" />
      </NativeTabs.Trigger>
      <NativeTabs.Trigger name="settings">
        <NativeTabs.Trigger.Label>{t('tabs.settings')}</NativeTabs.Trigger.Label>
        <NativeTabs.Trigger.Icon sf="gearshape.fill" md="settings" />
      </NativeTabs.Trigger>
    </NativeTabs>
  );
}
