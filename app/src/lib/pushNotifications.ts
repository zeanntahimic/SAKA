/**
 * Push Notification Service, app side (UC5). After log in, the phone asks for permission and sends its
 * Expo push token to the backend (POST /notifications/push-token); logging out removes it.
 * Tapping a notification opens the screen in its `open_target`.
 *
 * Expo Go on Android cannot receive push (Expo SDK 53+), so in Expo Go this does nothing; the
 * notifications still appear in the Alerts screen. It starts working in a development build
 * (which also sets the EAS projectId this needs).
 *
 * expo-notifications is loaded only outside Expo Go, so Expo Go does not complain about it.
 */
import 'expo-sqlite/localStorage/install';

import Constants, { ExecutionEnvironment } from 'expo-constants';
import { router, type Href } from 'expo-router';
import { Platform } from 'react-native';

import { apiDelete, apiPost } from './api';

const TOKEN_KEY = 'saka.pushToken';
const ANDROID_CHANNEL = 'default'; // the backend sends with this channelId (backend/services/push.py)

/** Push can only work in a development or store build, not in Expo Go. */
export const pushPossible = Constants.executionEnvironment !== ExecutionEnvironment.StoreClient && Platform.OS !== 'web';

function projectId(): string | undefined {
  return Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId;
}

/** Ask permission, get this phone's token and give it to the backend. Never throws. */
export async function registerForPush(): Promise<void> {
  if (!pushPossible || !projectId()) return;
  try {
    const Notifications = await import('expo-notifications');
    Notifications.setNotificationHandler({
      handleNotification: async () => ({
        shouldShowBanner: true,
        shouldShowList: true,
        shouldPlaySound: true,
        shouldSetBadge: false,
      }),
    });
    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync(ANDROID_CHANNEL, {
        name: 'SAKA alerts',
        importance: Notifications.AndroidImportance.HIGH,
      });
    }
    let { status } = await Notifications.getPermissionsAsync();
    if (status !== 'granted') status = (await Notifications.requestPermissionsAsync()).status;
    if (status !== 'granted') return;

    const { data: token } = await Notifications.getExpoPushTokenAsync({ projectId: projectId() });
    await apiPost('/notifications/push-token', { token });
    localStorage.setItem(TOKEN_KEY, token);
  } catch {
    // No push this time (no internet, no permission...). The Alerts screen still has everything.
  }
}

/** Before logging out: this phone stops getting the user's notifications. Never throws. */
export async function unregisterForPush(): Promise<void> {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) return;
  localStorage.removeItem(TOKEN_KEY);
  await apiDelete('/notifications/push-token', { token }).catch(() => {});
}

/** Open the screen a tapped notification points to. Returns a function that stops listening. */
export function listenForNotificationTaps(): () => void {
  if (!pushPossible) return () => {};
  let subscription: { remove: () => void } | null = null;
  let stopped = false;
  import('expo-notifications').then((Notifications) => {
    if (stopped) return;
    subscription = Notifications.addNotificationResponseReceivedListener((response) => {
      const target = response.notification.request.content.data?.open_target;
      if (typeof target === 'string' && target.startsWith('/')) router.push(target as Href);
    });
  });
  return () => {
    stopped = true;
    subscription?.remove();
  };
}
