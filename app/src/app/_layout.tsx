/**
 * The root of the app. It sets up translations, settings and the session, then decides which
 * group of screens is open. Stack.Protected hides a whole folder unless its guard is true,
 * so a guest can never land on a farmer screen (docs.expo.dev/router/advanced/protected).
 */
import '@/i18n';

import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';

import { MyCropsProvider } from '@/state/myCrops';
import { SavedCropsProvider } from '@/state/savedCrops';
import { SessionProvider, useSession } from '@/state/session';
import { SettingsProvider } from '@/state/settings';

function RoleRoutes() {
  const { role } = useSession();
  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="index" />
      <Stack.Protected guard={role === 'guest'}>
        <Stack.Screen name="guest" />
      </Stack.Protected>
      <Stack.Protected guard={role === 'farmer'}>
        <Stack.Screen name="farmer" />
      </Stack.Protected>
      <Stack.Protected guard={role === 'admin'}>
        <Stack.Screen name="admin" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SettingsProvider>
      <SessionProvider>
        <SavedCropsProvider>
          <MyCropsProvider>
            <StatusBar style="dark" />
            <RoleRoutes />
          </MyCropsProvider>
        </SavedCropsProvider>
      </SessionProvider>
    </SettingsProvider>
  );
}
