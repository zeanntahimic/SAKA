/** The Planner tab has its own stack, so a plan opens inside the tab. */
import { Stack } from 'expo-router';

export const unstable_settings = { anchor: 'index' };

export default function PlannerStack() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
