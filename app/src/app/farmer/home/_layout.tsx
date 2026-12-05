/** The Home tab has its own stack, so Alerts opens inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function HomeStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
