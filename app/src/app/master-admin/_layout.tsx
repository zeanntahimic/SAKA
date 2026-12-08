/**
 * Master Admin tabs. For now: Statistics (UC16) and Settings.
 * The Admin Control tab (verify admins, invite links, change log) comes with UC14.
 * A plain folder (not a group), like farmer/ and admin/, so its routes never clash with theirs.
 */
import { Tabs } from 'expo-router/js-tabs';
import { useTranslation } from 'react-i18next';

import { tabIcon, tabScreenOptions } from '@/components/tabBar';

export default function MasterAdminTabs() {
  const { t } = useTranslation();
  return (
    <Tabs screenOptions={tabScreenOptions}>
      <Tabs.Screen
        name="statistics"
        options={{ title: t('tabs.stats'), tabBarIcon: tabIcon({ ios: 'chart.bar.fill', android: 'bar_chart', web: 'bar_chart' }) }}
      />
      <Tabs.Screen
        name="settings"
        options={{ title: t('nav.settings'), tabBarIcon: tabIcon({ ios: 'gearshape.fill', android: 'settings', web: 'settings' }) }}
      />
    </Tabs>
  );
}
