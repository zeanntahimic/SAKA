/**
 * Delete a crop (UC6, wireframe wf_11a), used by the Crop Database list and the Edit Crop screen.
 * Asks first ("Delete [crop]?"), then calls the backend (DELETE /crops/{id}, backend/business/crops.py).
 * A crop in a farmer's My Crops is refused: "This crop is in a farmer's My Crops. Hide it instead."
 */
import type { TFunction } from 'i18next';
import { Alert } from 'react-native';

import { ApiError, apiDelete } from './api';

export function askToDeleteCrop(
  t: TFunction,
  crop: { crop_id: number | string; name_english: string },
  onDeleted: () => void,
) {
  Alert.alert(t('admin.deleteTitle', { crop: crop.name_english }), t('admin.deleteBody'), [
    { text: t('common.cancel'), style: 'cancel' },
    {
      text: t('common.delete'),
      style: 'destructive',
      onPress: async () => {
        try {
          await apiDelete(`/crops/${crop.crop_id}`);
          onDeleted();
        } catch (problem) {
          if (problem instanceof ApiError && problem.code === 'in_my_crops') Alert.alert(t('admin.cantDelete'));
          else if (problem instanceof ApiError && problem.code === 'network') Alert.alert(t('common.needsInternet'));
          else Alert.alert(problem instanceof ApiError ? problem.message : t('errors.unknown'));
        }
      },
    },
  ]);
}
