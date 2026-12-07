/** Edit a planting date (UC4 "Farmer Edits a Planting Date"): every date is worked out again. */
import { router, useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Alert } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { Screen } from '@/components/Screen';
import { PlantingDateForm } from '@/components/PlantingDateForm';
import { problemText } from '@/lib/myCropMessages';
import { useMyCrops } from '@/state/myCrops';

export default function EditPlantingDateScreen() {
  const { t } = useTranslation();
  const { entryId } = useLocalSearchParams<{ entryId: string }>();
  const myCrops = useMyCrops();
  const entry = myCrops.items.find((item) => item.entry_id === Number(entryId));

  if (!entry || !entry.crop) {
    return (
      <Screen>
        <BackHeader title={t('myCrops.plantingDate')} />
        <AppText muted>{t('crop.notAvailableNow')}</AppText>
      </Screen>
    );
  }

  return (
    <PlantingDateForm
      crop={entry.crop}
      initialDate={entry.planting_date}
      submitLabel={t('myCrops.saveDate')}
      onSubmit={async (plantingDate) => {
        const result = await myCrops.editDate(entry.entry_id, plantingDate);
        const problem = problemText(result, t);
        if (problem) return problem;
        if (result.ok && result.alreadyReady) Alert.alert(t('myCrops.alreadyReady'));
        router.back();
        return null;
      }}
    />
  );
}
