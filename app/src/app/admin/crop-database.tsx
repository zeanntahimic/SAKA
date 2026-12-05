/** Admin crop database (UC6, wireframes wf_11 and wf_19). */
import { useTranslation } from 'react-i18next';

import { PlaceholderScreen } from '@/components/PlaceholderScreen';

export default function AdminCropDatabaseScreen() {
  const { t } = useTranslation();
  return <PlaceholderScreen title={t('tabs.crops')} />;
}
