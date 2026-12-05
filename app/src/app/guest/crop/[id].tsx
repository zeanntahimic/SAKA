/** Crop details for guests (UC2, wireframe wf_04). */
import { useLocalSearchParams } from 'expo-router';

import { CropDetails } from '@/components/CropDetails';

export default function GuestCropDetailsScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <CropDetails cropId={Number(id)} />;
}
