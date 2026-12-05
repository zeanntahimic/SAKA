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

import { supabase } from '@/lib/supabase';

export type AppRole = 'guest' | 'farmer' | 'admin' | 'master_admin';

type Session = {
  ready: boolean; // false while we are still checking the saved login
  role: AppRole;
  /** TEMPORARY (development only): look at farmer/admin screens before log in exists. Remove in UC1. */
  setPreviewRole: (role: AppRole | null) => void;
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
  const [accountRole, setAccountRole] = useState<AppRole>('guest');
  const [previewRole, setPreviewRole] = useState<AppRole | null>(null);

  useEffect(() => {
    supabase.auth.getSession().then(async ({ data }) => {
      setAccountRole(await loadRole(data.session?.user.id));
      setReady(true);
    });
    const { data: listener } = supabase.auth.onAuthStateChange((_event, session) => {
      loadRole(session?.user.id).then(setAccountRole);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  const role = __DEV__ && previewRole ? previewRole : accountRole;

  return (
    <SessionContext.Provider value={{ ready, role, setPreviewRole }}>{children}</SessionContext.Provider>
  );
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
