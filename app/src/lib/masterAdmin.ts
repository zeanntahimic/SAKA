/**
 * Master Admin Dashboard (UC14) and admin sign-up through an invite link (UC1): calls to the backend
 * (backend/business/admin_accounts.py and crop_changes.py). Nothing here is kept on the phone.
 */
import { Share } from 'react-native';

import { apiGet, apiPost } from './api';

export type AdminStatus = 'Pending' | 'Active' | 'Declined' | 'Deactivated';
export type LinkStatus = 'Unused' | 'Used' | 'Cancelled' | 'Expired';

export type AdminAccount = {
  user_id: string;
  name: string;
  affiliation: string | null;
  office_or_organization: string | null;
  position: string | null;
  prc_number: string | null;
  phone_number: string; // partly hidden, e.g. +63917****456
  admin_status: AdminStatus;
  created_at: string;
  upgraded_from_farmer: boolean;
  deactivation_reason: string | null;
};

export type InviteLink = {
  invite_id: number;
  link: string; // saka://invite/<code>
  link_code: string;
  invitee_name: string | null;
  invitee_office: string | null;
  invitee_position: string | null;
  created_at: string;
  expires_at: string;
  days_left: number;
  status: LinkStatus;
};

export type ChangeAction = 'add' | 'edit' | 'hide' | 'unhide' | 'delete' | 'undo';

export type ChangeLogEntry = {
  log_id: number;
  action: ChangeAction;
  crop_id: number;
  crop_name: string;
  admin_name: string;
  changed_at: string;
  changes: { field: string; old: unknown; new: unknown }[];
  undone: boolean;
  undone_by: string | null;
  undo_reason: string | null;
  can_undo: boolean;
};

export const loadAdmins = () => apiGet<AdminAccount[]>('/master-admin/admins');
export const loadInviteLinks = () => apiGet<InviteLink[]>('/master-admin/invites');
export const loadChangeLog = () => apiGet<ChangeLogEntry[]>('/master-admin/change-log');

export const verifyAdmin = (userId: string) => apiPost<AdminAccount>(`/master-admin/admins/${userId}/verify`);
export const declineAdmin = (userId: string) => apiPost<AdminAccount>(`/master-admin/admins/${userId}/decline`);
export const deactivateAdmin = (userId: string, reason: string) =>
  apiPost<AdminAccount>(`/master-admin/admins/${userId}/deactivate`, { reason });

export const createInviteLink = () => apiPost<InviteLink>('/master-admin/invites', {});
export const cancelInviteLink = (inviteId: number) => apiPost<InviteLink>(`/master-admin/invites/${inviteId}/cancel`);

export const undoChange = (logId: number, reason: string) =>
  apiPost<{ undone: number }>(`/master-admin/change-log/${logId}/undo`, { reason });

/** Opens the phone's Share menu (Messenger, SMS, ...) with the invite link and how to use it (C35). */
export function shareInviteLink(link: InviteLink, message: string) {
  return Share.share({ message: `${message}\n\n${link.link}` });
}

// --- Admin sign-up (guests) ------------------------------------------------------------------

/** What the backend says about a pasted invite link. */
export const openInviteLink = (code: string) =>
  apiGet<InviteLink>(`/auth/invite/${encodeURIComponent(code)}`);

export type AdminSignUp = {
  link: string;
  first_name: string;
  last_name: string;
  affiliation: string;
  affiliation_other: string | null;
  office_or_organization: string;
  position: string;
  prc_number: string | null;
  phone_number: string;
  psgc_code: string;
  push_alerts: boolean;
  sms_alerts: boolean;
  responsibility_accepted: boolean;
  language: string;
};

export const adminSignUp = (body: AdminSignUp) =>
  apiPost<{ sent_to: string; resend_purpose: 'login' | 'signup' }>('/auth/invite/sign-up', body);

/** "saka://invite/abc", a message that contains it, or just "abc" -> "abc" (same rule as the backend). */
export function inviteCode(text: string): string {
  let rest = text.trim();
  const at = rest.indexOf('invite/');
  if (at >= 0) rest = rest.slice(at + 'invite/'.length);
  return (rest.split(/\s+/)[0] ?? '').replace(/^[\s/.,]+|[\s/.,]+$/g, '');
}
