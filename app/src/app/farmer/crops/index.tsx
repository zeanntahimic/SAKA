/** Search and filter crops (UC2, wireframe wf_03). The "Saved" list (UC3) is added next. */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';

import { CropSearch } from '@/components/CropSearch';
import { Screen } from '@/components/Screen';

export default function FarmerCropsScreen() {
  const { t } = useTranslation();
  return (
    <Screen title={t('tabs.crops')}>
      <CropSearch
        onOpenCrop={(cropId) => router.push({ pathname: '/farmer/crops/[id]', params: { id: String(cropId) } })}
      />
    </Screen>
  );
}
