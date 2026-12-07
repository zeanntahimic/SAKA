/** The My Crops tab has its own stack, so "Edit date" opens inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function MyCropsStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
