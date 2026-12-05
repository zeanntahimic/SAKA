/**
 * Who is using the app, and so which group of screens they may open
 * (Role and Access Control, CLAUDE.md section 4; the backend checks again in access.py).
 *
 *   guest        -> src/app/guest/   (no account)
 *   farmer       -> src/app/farmer/  (farmers, and admins who are not Active)
 *   admin        -> src/app/admin/   (admins with admin_status = 'Active')
 *   master_admin -> no screens in the MVP yet
 */
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';

import { clearCropLibrary } from '@/lib/cropLibrary';
import { supabase } from '@/lib/supabase';

export type AppRole = 'guest' | 'farmer' | 'admin' | 'master_admin';

type Session = {
  ready: boolean; // false while we are still checking the saved login
  role: AppRole;
  /** Log out: forget the saved login on this phone. The role guard then shows the log in page. */
  logOut: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

/** Turn the account row into the screen group, the same way access.py does. */
function toAppRole(row: { role: string; admin_status: string | null } | null): AppRole {
  if (!row) return 'guest';
  if (row.role === 'master_admin') return 'master_admin';
  if (row.role === 'admin' && row.admin_status === 'Active') return 'admin';
  return 'farmer';
}

async function loadRole(userId: string | undefined): Promise<AppRole> {
  if (!userId) return 'guest';
  const { data } = await supabase
    .from('users')
    .select('role, admin_status')
    .eq('user_id', userId)
    .maybeSingle();
  return toAppRole(data);
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [role, setRole] = useState<AppRole>('guest');

  useEffect(() => {
    supabase.auth.getSession().then(async ({ data }) => {
      setRole(await loadRole(data.session?.user.id));
      setReady(true);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      // Supabase asks not to call it again inside this callback, so load the role just after.
      setTimeout(() => loadRole(session?.user.id).then(setRole), 0);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  async function logOut() {
    // Logging out clears the offline crop library from the phone (CLAUDE.md section 5).
    // TODO (UC3): also clear the Saved Crops list kept on the phone.
    await supabase.auth.signOut();
    clearCropLibrary();
  }

  return <SessionContext.Provider value={{ ready, role, logOut }}>{children}</SessionContext.Provider>;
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
    case 'guest':
      return '/guest/login' as const;
    default:
      return null; // master_admin: no screens in the MVP yet
  }
}
