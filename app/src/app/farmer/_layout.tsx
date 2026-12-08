/**
 * Farmer tabs (wireframes: Home, Crops, My Crops, Planner, Settings).
 * Planner = AI Planning Assistant (UC8).
 */
import { Tabs } from 'expo-router/js-tabs';
import { useTranslation } from 'react-i18next';

import { RejectedSuggestionPopup } from '@/components/RejectedSuggestionPopup';
import { tabIcon, tabScreenOptions } from '@/components/tabBar';

/** Opening a deeper screen directly (e.g. a crop after log in) still puts Home underneath. */
export const unstable_settings = { anchor: 'home' };

export default function FarmerTabs() {
  const { t } = useTranslation();
  return (
    <>
      {/* Rejected crop suggestion: blocks the farmer screens until "Noted!" (UC7). */}
      <RejectedSuggestionPopup />
      <Tabs screenOptions={tabScreenOptions}>
        <Tabs.Screen
          name="home"
          options={{ title: t('nav.home'), tabBarIcon: tabIcon({ ios: 'house.fill', android: 'home', web: 'home' }) }}
        />
        <Tabs.Screen
          name="crops"
          options={{ title: t('tabs.crops'), tabBarIcon: tabIcon({ ios: 'leaf.fill', android: 'grass', web: 'grass' }) }}
        />
        <Tabs.Screen
          name="my-crops"
          options={{
            title: t('nav.myCrops'),
            tabBarIcon: tabIcon({ ios: 'list.bullet', android: 'potted_plant', web: 'potted_plant' }),
          }}
        />
        <Tabs.Screen
          name="planner"
          options={{
            title: t('nav.aiPlanner'),
            tabBarIcon: tabIcon({ ios: 'list.bullet.clipboard', android: 'event_note', web: 'event_note' }),
          }}
        />
        <Tabs.Screen
          name="settings"
          options={{
            title: t('nav.settings'),
            tabBarIcon: tabIcon({ ios: 'gearshape.fill', android: 'settings', web: 'settings' }),
          }}
        />
      </Tabs>
    </>
  );
}
