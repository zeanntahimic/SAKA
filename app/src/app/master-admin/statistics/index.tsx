/**
 * Master Admin Statistics (UC16 Scenario 3, Figure 16.2.3): the same page as the admins' Stats tab.
 * The rest of the Master Admin Dashboard (admins, invite links, change log) comes with UC14.
 */
import { useTranslation } from 'react-i18next';

import { StatisticsView } from '@/components/StatisticsView';

export default function MasterAdminStatsScreen() {
  const { t } = useTranslation();
  return (
    <StatisticsView
      badge={t('masterAdmin.badge')}
      cropHref={(cropId, period, psgcCode) => ({
        pathname: '/master-admin/statistics/crop/[cropId]',
        params: { cropId: String(cropId), period, psgc_code: psgcCode ?? '' },
      })}
    />
  );
}
