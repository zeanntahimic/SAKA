/**
 * The Crops tab has its own stack, so a crop's details open inside the tab
 * (Expo Router native tabs: nest a Stack inside a tab to push screens).
 */
import { Stack } from 'expo-router';

/** A crop opened directly has the crop list underneath, so Back works. */
export const unstable_settings = { anchor: 'index' };

export default function FarmerCropsStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
