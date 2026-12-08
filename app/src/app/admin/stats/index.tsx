/** Admin Stats tab: the Statistics page (UC16, wireframe wf_13). */
import { useTranslation } from 'react-i18next';

import { StatisticsView } from '@/components/StatisticsView';

export default function AdminStatsScreen() {
  const { t } = useTranslation();
  return (
    <StatisticsView
      badge={t('admin.badge')}
      cropHref={(cropId, period, psgcCode) => ({
        pathname: '/admin/stats/crop/[cropId]',
        params: { cropId: String(cropId), period, psgc_code: psgcCode ?? '' },
      })}
    />
  );
}
