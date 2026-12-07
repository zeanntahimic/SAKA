/** The admin Crops tab has its own stack, so Add / Edit crop opens inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function CropDatabaseStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
