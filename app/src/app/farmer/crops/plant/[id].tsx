/** Add a planted crop to My Crops (UC4 "Farmer Adds a Planted Crop", wireframe wf_17). */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { Screen } from '@/components/Screen';
import { PlantingDateForm } from '@/components/PlantingDateForm';
import { savedCrop } from '@/lib/cropLibrary';
import { problemText } from '@/lib/myCropMessages';
import { chooseOfflineAccess } from '@/lib/offlineChoice';
import { useMyCrops } from '@/state/myCrops';
import { useSession } from '@/state/session';

export default function PlantCropScreen() {
  const { t } = useTranslation();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { offlineSetting } = useSession();
  const myCrops = useMyCrops();
  const crop = savedCrop(Number(id));

  if (!crop) {
    return (
      <Screen>
        <BackHeader title={t('myCrops.plantingDate')} />
        <AppText muted>{t('crop.notAvailableNow')}</AppText>
      </Screen>
    );
  }

  return (
    <PlantingDateForm
      crop={crop}
      submitLabel={t('myCrops.addToMyCrops')}
      onSubmit={async (plantingDate) => {
        const keepOffline = await chooseOfflineAccess(offlineSetting, t, 'plant');
        if (keepOffline === null) return null; // cancelled
        const result = await myCrops.add(crop.crop_id, plantingDate, keepOffline);
        const problem = problemText(result, t);
        if (problem) return problem;
        if (result.ok && result.alreadyReady) Alert.alert(t('myCrops.alreadyReady'));
        // Back to the crop, then over to the My Crops tab to see it.
        router.back();
        router.navigate('/farmer/my-crops');
        return null;
      }}
    />
  );
}
