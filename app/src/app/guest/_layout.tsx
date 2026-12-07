/** Screens for guests (no account): log in / sign up, and browsing crops. */
import { Stack } from 'expo-router';

export default function GuestLayout() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
