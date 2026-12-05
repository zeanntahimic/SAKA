/** Farmer home (wireframe wf_02): weather, storm alert, my crops, crops in season. Filled in during the MVP. */
import { useTranslation } from 'react-i18next';

import { PlaceholderScreen } from '@/components/PlaceholderScreen';

export default function FarmerHomeScreen() {
  const { t } = useTranslation();
  return <PlaceholderScreen title={t('tabs.home')} />;
}
