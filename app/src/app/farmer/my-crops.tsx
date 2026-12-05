/** My Crops (UC4, wireframe wf_05). */
import { useTranslation } from 'react-i18next';

import { PlaceholderScreen } from '@/components/PlaceholderScreen';

export default function FarmerMyCropsScreen() {
  const { t } = useTranslation();
  return <PlaceholderScreen title={t('tabs.myCrops')} />;
}
