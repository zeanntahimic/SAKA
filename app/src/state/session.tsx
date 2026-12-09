/**
 * Who is using the app, and so which group of screens they may open
 * (Role and Access Control, CLAUDE.md section 4; the backend checks again in access.py).
 *
 *   guest        -> src/app/guest/   (no account)
 *   farmer       -> src/app/farmer/  (farmers, and admins who are not Active)
 *   admin        -> src/app/admin/   (admins with admin_status = 'Active')
 *   master_admin -> src/app/master-admin/ (Admin Control (UC14), Statistics, Settings)
 *
 * The account is read again whenever the app comes back to the screen, so an admin who was just verified
 * or deactivated by the Master Admin (UC14) gets the right screens without logging out.
 */
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { AppState } from 'react-native';

import { clearCropLibrary } from '@/lib/cropLibrary';
import { clearMyCropsCopy } from '@/lib/myCropsCopy';
import { clearAlertsSeen } from '@/lib/newAlerts';
import { unregisterForPush } from '@/lib/pushNotifications';
import { clearSavedCropsCopy } from '@/lib/savedCropsCopy';
import { clearSeasonPeriodsCopy } from '@/lib/seasonPeriods';
import { supabase } from '@/lib/supabase';

export type AppRole = 'guest' | 'farmer' | 'admin' | 'master_admin';

/** Users > offline_setting: what happens to a crop's offline copy when it is saved (UC3). */
export type OfflineSetting = 'Ask me each time' | 'Always save offline' | 'Never save offline';

/** users.admin_status (admins only). */
export type AdminStatus = 'Pending' | 'Active' | 'Declined' | 'Deactivated';

type Account = {
  role: AppRole;
  userId: string | null; // null for guests
  offlineSetting: OfflineSetting;
  adminStatus: AdminStatus | null; // shown to a Pending / Declined / Deactivated admin on the farmer Home
  tourSeen: boolean; // UC15: the account's Quick Tour was seen (guests: kept on the phone, state/tour.tsx)
};

const GUEST: Account = { role: 'guest', userId: null, offlineSetting: 'Ask me each time', adminStatus: null, tourSeen: true };

type Session = Account & {
  ready: boolean; // false while we are still checking the saved login
  /** Log out: forget the saved login on this phone. The role guard then shows the log in page. */
  logOut: () => Promise<void>;
  /** Read the account row again (e.g. after the offline setting was changed in Settings). */
  reload: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

/** Turn the account row into the screen group, the same way access.py does. */
function toAppRole(row: { role: string; admin_status: string | null } | null): AppRole {
  if (!row) return 'guest';
  if (row.role === 'master_admin') return 'master_admin';
  if (row.role === 'admin' && row.admin_status === 'Active') return 'admin';
  return 'farmer';
}

async function loadAccount(userId: string | undefined): Promise<Account> {
  if (!userId) return GUEST;
  const { data } = await supabase
    .from('users')
    .select('role, admin_status, offline_setting, tour_seen')
    .eq('user_id', userId)
    .maybeSingle();
  if (!data) return GUEST;
  return {
    role: toAppRole(data),
    userId,
    offlineSetting: data.offline_setting as OfflineSetting,
    adminStatus: data.role === 'admin' ? (data.admin_status as AdminStatus | null) : null,
    tourSeen: data.tour_seen !== false,
  };
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [account, setAccount] = useState<Account>(GUEST);

  useEffect(() => {
    supabase.auth.getSession().then(async ({ data }) => {
      setAccount(await loadAccount(data.session?.user.id));
      setReady(true);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      // Supabase asks not to call it again inside this callback, so load the account just after.
      setTimeout(() => loadAccount(session?.user.id).then(setAccount), 0);
    });
    // Back to the app: read the account again (verified or deactivated by the Master Admin meanwhile?).
    const appState = AppState.addEventListener('change', (state) => {
      if (state !== 'active') return;
      supabase.auth.getSession().then(({ data }) => loadAccount(data.session?.user.id).then(setAccount));
    });
    return () => {
      listener.subscription.unsubscribe();
      appState.remove();
    };
  }, []);

  async function logOut() {
    // Logging out clears the offline crop library and saved lists (Saved Crops, My Crops) from the phone,
    // and this phone stops getting the user's push notifications (done first, while still logged in).
    await unregisterForPush();
    await supabase.auth.signOut();
    clearCropLibrary();
    clearSavedCropsCopy();
    clearMyCropsCopy();
    clearSeasonPeriodsCopy();
    clearAlertsSeen();
  }

  async function reload() {
    const { data } = await supabase.auth.getSession();
    setAccount(await loadAccount(data.session?.user.id));
  }

  return <SessionContext.Provider value={{ ...account, ready, logOut, reload }}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession must be used inside <SessionProvider>');
  return session;
}

/** The first screen for each role. */
export function homeFor(role: AppRole) {
  switch (role) {
    case 'farmer':
      return '/farmer/home' as const;
    case 'admin':
      return '/admin/crop-database' as const;
    case 'master_admin':
      return '/master-admin/admin-control' as const;
    case 'guest':
      return '/guest/login' as const;
  }
}
