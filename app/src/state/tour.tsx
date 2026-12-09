/**
 * Quick Tour (UC15, wireframe wf_10; Lucid "Quick Tour" states: Not Seen -> Showing Step -> Ending -> Seen
 * -> Replaying). One tour per role, with the team's texts (tour.* in en.json / ceb.json):
 *   guest   search bar, filters, crop list, crop details; the last step offers "Sign Up" or "End Tour".
 *           Starts after "Continue as Guest"; once per phone (kept on the phone).
 *   farmer  Home, Saved Crops, My Crops, AI Planner, Check Planting / Harvest, Suggest a Crop, Settings.
 *           Starts after the first sign-up (users.tour_seen is false).
 *   admin   Crop Database, Crop Management, crop requests, Statistics, admin alerts, Settings.
 *           Starts at the first log in after the Master Admin approved the account.
 * The Master Admin has no tour. "Next" and "Skip" on every step; Skip also counts as seen.
 * Replay: Settings > Help > "Replay Quick Tour" (guests replay the guest tour).
 *
 * How it looks (C39): each step opens the screen it talks about, the screen is dimmed, and the step card
 * ("STEP 2 OF 5", the text, dots, Skip / Next) sits above the tab bar, like wf_10.
 */
import '@/lib/localStorageSetup';

import { router, type Href } from 'expo-router';
import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { colors, radii, spacing } from '@/components/theme';
import { apiPost } from '@/lib/api';
import { useSession } from '@/state/session';

export type TourRole = 'guest' | 'farmer' | 'admin';
type Step = { text: string; screen: Href };

export const TOURS: Record<TourRole, Step[]> = {
  guest: [
    { text: 'tour.guest.search', screen: '/guest/browse' },
    { text: 'tour.guest.filters', screen: '/guest/browse' },
    { text: 'tour.guest.list', screen: '/guest/browse' },
    { text: 'tour.guest.details', screen: '/guest/browse' },
    { text: 'tour.guest.last', screen: '/guest/browse' },
  ],
  farmer: [
    { text: 'tour.farmer.dashboard', screen: '/farmer/home' },
    { text: 'tour.farmer.saved', screen: '/farmer/crops' },
    { text: 'tour.farmer.myCrops', screen: '/farmer/my-crops' },
    { text: 'tour.farmer.ai', screen: '/farmer/planner' },
    { text: 'tour.farmer.checks', screen: '/farmer/my-crops' },
    { text: 'tour.farmer.suggest', screen: '/farmer/home' },
    { text: 'tour.farmer.settings', screen: '/farmer/settings' },
  ],
  admin: [
    { text: 'tour.admin.dashboard', screen: '/admin/crop-database' },
    { text: 'tour.admin.crops', screen: '/admin/crop-database' },
    { text: 'tour.admin.suggestions', screen: '/admin/requests' },
    { text: 'tour.admin.stats', screen: '/admin/stats' },
    { text: 'tour.admin.alerts', screen: '/admin/crop-database' },
    { text: 'tour.admin.settings', screen: '/admin/settings' },
  ],
};

const GUEST_SEEN_KEY = 'saka.tourSeen.guest';

export function guestTourSeen(): boolean {
  return localStorage.getItem(GUEST_SEEN_KEY) === 'yes';
}

type Running = { role: TourRole; step: number; replay: boolean };
type Tour = {
  running: Running | null;
  /** Start a role's tour (replay = from Settings > Help: nothing is marked seen again). */
  start: (role: TourRole, replay?: boolean) => void;
};

const TourContext = createContext<Tour | null>(null);

export function TourProvider({ children }: { children: ReactNode }) {
  const [running, setRunning] = useState<Running | null>(null);

  const start = useCallback((role: TourRole, replay = false) => {
    setRunning((current) => current ?? { role, step: 0, replay });
    router.navigate(TOURS[role][0].screen);
  }, []);

  return (
    <TourContext.Provider value={{ running, start }}>
      {children}
      {running ? <TourCard running={running} setRunning={setRunning} /> : null}
    </TourContext.Provider>
  );
}

export function useTour(): Tour {
  const tour = useContext(TourContext);
  if (!tour) throw new Error('useTour must be used inside TourProvider');
  return tour;
}

function TourCard({ running, setRunning }: { running: Running; setRunning: (next: Running | null) => void }) {
  const { t } = useTranslation();
  const insets = useSafeAreaInsets();
  const { reload } = useSession();
  const steps = TOURS[running.role];
  const last = running.step === steps.length - 1;

  async function end(then?: Href) {
    setRunning(null);
    if (then) router.navigate(then);
    if (running.replay) return;
    // Ending -> Seen. Skip counts as seen too.
    if (running.role === 'guest') {
      localStorage.setItem(GUEST_SEEN_KEY, 'yes');
      return;
    }
    try {
      await apiPost('/tour/seen');
      await reload();
    } catch {
      // No internet: the tour may show again next time; nothing else breaks.
    }
  }

  function next() {
    const step = running.step + 1;
    router.navigate(steps[step].screen);
    setRunning({ ...running, step });
  }

  return (
    <View style={styles.dim} accessibilityViewIsModal>
      <View style={[styles.card, { marginBottom: insets.bottom + 72 }]}>
        <AppText variant="small" style={styles.stepOf}>
          {t('tour.stepOf', { step: running.step + 1, count: steps.length })}
        </AppText>
        <AppText style={{ fontSize: 20, lineHeight: 28, fontWeight: '700' }}>{t(steps[running.step].text)}</AppText>
        <View style={styles.dots} accessible={false}>
          {steps.map((step, index) => (
            <View key={step.text} style={[styles.dot, index === running.step && styles.dotOn]} />
          ))}
        </View>
        {last && running.role === 'guest' ? (
          <View style={styles.buttons}>
            <View style={{ flex: 1 }}>
              <BigButton variant="secondary" label={t('tour.endTour')} onPress={() => void end()} />
            </View>
            <View style={{ flex: 1 }}>
              <BigButton label={t('tour.signUp')} onPress={() => void end({ pathname: '/guest/login', params: { mode: 'signup' } })} />
            </View>
          </View>
        ) : (
          <View style={styles.buttons}>
            {!last ? (
              <View style={{ flex: 1 }}>
                <BigButton variant="secondary" label={t('tour.skip')} onPress={() => void end()} />
              </View>
            ) : null}
            <View style={{ flex: 1 }}>
              <BigButton label={last ? t('tour.endTour') : t('tour.next')} onPress={last ? () => void end() : next} />
            </View>
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  dim: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    backgroundColor: 'rgba(22, 48, 30, 0.55)',
    justifyContent: 'flex-end',
    padding: spacing.md,
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radii.card,
    padding: spacing.md,
    gap: spacing.sm,
    borderWidth: 2,
    borderColor: colors.primaryDark,
  },
  stepOf: { fontWeight: '700', color: colors.primary, letterSpacing: 1 },
  dots: { flexDirection: 'row', gap: 6 },
  dot: { width: 10, height: 10, borderRadius: 5, borderWidth: 1, borderColor: colors.primaryDark },
  dotOn: { backgroundColor: colors.primaryDark },
  buttons: { flexDirection: 'row', gap: spacing.sm },
});
