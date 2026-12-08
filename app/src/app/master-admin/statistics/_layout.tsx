/** The Master Admin Statistics tab has its own stack, so a crop's statistics open inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function StatsStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
