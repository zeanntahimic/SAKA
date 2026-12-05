/** Search and filter crops (UC2, wireframe wf_03) and Saved crops (UC3). */
import { useTranslation } from 'react-i18next';

import { PlaceholderScreen } from '@/components/PlaceholderScreen';

export default function FarmerCropsScreen() {
  const { t } = useTranslation();
  return <PlaceholderScreen title={t('tabs.crops')} />;
}
