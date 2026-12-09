/**
 * The root of the app. It sets up translations, settings and the session, then decides which
 * group of screens is open. Stack.Protected hides a whole folder unless its guard is true,
 * so a guest can never land on a farmer screen (docs.expo.dev/router/advanced/protected).
 */
import '@/i18n';

import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';

import { listenForNotificationTaps, registerForPush } from '@/lib/pushNotifications';

import { MyCropsProvider } from '@/state/myCrops';
import { SavedCropsProvider } from '@/state/savedCrops';
import { SessionProvider, useSession } from '@/state/session';
import { SettingsProvider } from '@/state/settings';
import { TourProvider } from '@/state/tour';

function RoleRoutes() {
  const { role, userId } = useSession();

  // Push notifications (UC5): register this phone after log in; open the right screen when one is tapped.
  useEffect(() => {
    if (userId) registerForPush();
  }, [userId]);
  useEffect(() => listenForNotificationTaps(), []);

  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="index" />
      {/* Terms, Privacy Policy and Help: open to every role, guests too. */}
      <Stack.Screen name="info/[page]" />
      <Stack.Protected guard={role === 'guest'}>
        <Stack.Screen name="guest" />
      </Stack.Protected>
      {/* Active admins may use every farmer feature too (CLAUDE.md section 4): "Farmer view". */}
      <Stack.Protected guard={role === 'farmer' || role === 'admin'}>
        <Stack.Screen name="farmer" />
      </Stack.Protected>
      <Stack.Protected guard={role === 'admin'}>
        <Stack.Screen name="admin" />
      </Stack.Protected>
      <Stack.Protected guard={role === 'master_admin'}>
        <Stack.Screen name="master-admin" />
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
            {/* The Quick Tour card is drawn over every screen (UC15). */}
            <TourProvider>
              <RoleRoutes />
            </TourProvider>
          </MyCropsProvider>
        </SavedCropsProvider>
      </SessionProvider>
    </SettingsProvider>
  );
}
