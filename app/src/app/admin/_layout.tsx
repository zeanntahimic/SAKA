/**
 * Admin tabs (wireframes: Crops, Requests, Stats, Settings).
 * Requests = crop suggestions from farmers (UC7). Stats = crop usage statistics (UC16).
 */
import { Tabs } from 'expo-router/js-tabs';
import { useEffect } from 'react';
import { useTranslation } from 'react-i18next';

import { tabIcon, tabScreenOptions } from '@/components/tabBar';
import { useSession } from '@/state/session';
import { useTour } from '@/state/tour';

export default function AdminTabs() {
  const { t } = useTranslation();
  const { tourSeen } = useSession();
  const { start } = useTour();
  // UC15: the admin Quick Tour at the first log in after the Master Admin approved the account.
  useEffect(() => {
    if (!tourSeen) start('admin');
  }, [tourSeen, start]);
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
        name="stats"
        options={{ title: t('tabs.stats'), tabBarIcon: tabIcon({ ios: 'chart.bar.fill', android: 'bar_chart', web: 'bar_chart' }) }}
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
