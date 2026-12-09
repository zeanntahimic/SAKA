/**
 * Master Admin tabs: Admin Control (UC14: verify admins, invite links, change log), Statistics (UC16), Settings.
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
        name="admin-control"
        options={{
          title: t('tabs.adminControl'),
          tabBarIcon: tabIcon({ ios: 'person.badge.shield.checkmark.fill', android: 'admin_panel_settings', web: 'admin_panel_settings' }),
        }}
      />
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
