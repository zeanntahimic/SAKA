/** The admin Requests tab has its own stack, so "Approve and add" opens the Add Crop form inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function RequestsStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
