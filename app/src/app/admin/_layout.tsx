/**
 * Admin tabs (wireframes: Crops, Requests, Stats, Settings).
 * Requests = crop suggestions from farmers (UC7). Stats (UC16) comes later.
 */
import { Tabs } from 'expo-router/js-tabs';
import { useTranslation } from 'react-i18next';

import { tabIcon, tabScreenOptions } from '@/components/tabBar';

export default function AdminTabs() {
  const { t } = useTranslation();
  return (
    <Tabs screenOptions={tabScreenOptions}>
      <Tabs.Screen
        name="crop-database"
        options={{ title: t('tabs.crops'), tabBarIcon: tabIcon({ ios: 'leaf.fill', android: 'grass', web: 'grass' }) }}
      />
      <Tabs.Screen
        name="requests"
        options={{
          title: t('tabs.requests'),
          tabBarIcon: tabIcon({ ios: 'tray.full.fill', android: 'inbox', web: 'inbox' }),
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
  );
}
