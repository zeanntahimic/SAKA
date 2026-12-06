/** The Settings tab has its own stack, so its pages (My Location, Account, ...) open inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function SettingsStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
