/**
 * Admin Control (wireframes wf_14 and wf_14a, UC14 Master Admin Dashboard).
 *
 * Four views, picked with the chips at the top:
 *   Verify      - "Send admin invite link", admins waiting for verification (Decline asks first, wf_14a),
 *                 recent changes with Undo, and Unused invite links with Cancel (as in wf_14).
 *   Admins      - every admin with their status; Active ones can be deactivated (optional reason, asks first).
 *   Invites     - every invite link (Unused / Used / Cancelled / Expired); Unused ones can be shared again
 *                 or cancelled.
 *   Change log  - every crop change, newest first; edits show old -> new; Undo (optional reason, asks first).
 * The invite link is shared with the phone's Share menu; the invitee pastes it (docs/changes-from-labs.md C35).
 * Everything is checked again by the backend (backend/business/admin_accounts.py, crop_changes.py).
 */
import { useFocusEffect } from 'expo-router';
import type { TFunction } from 'i18next';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { SectionLabel } from '@/components/SettingsRows';
import { Tag } from '@/components/Tag';
import { TextField } from '@/components/TextField';
import { colors, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { toIsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import {
  cancelInviteLink,
  createInviteLink,
  deactivateAdmin,
  declineAdmin,
  loadAdmins,
  loadChangeLog,
  loadInviteLinks,
  shareInviteLink,
  undoChange,
  verifyAdmin,
  type AdminAccount,
  type AdminStatus,
  type ChangeLogEntry,
  type InviteLink,
  type LinkStatus,
} from '@/lib/masterAdmin';

type Section = 'verify' | 'admins' | 'invites' | 'changes';
type Data = { admins: AdminAccount[]; invites: InviteLink[]; changes: ChangeLogEntry[] };

const RECENT_CHANGES = 3; // on the Verify view, as in wf_14

/** A backend problem as text for the Master Admin. */
function problemText(problem: unknown, t: TFunction): string {
  if (!(problem instanceof ApiError)) return t('errors.unknown');
  if (problem.code === 'network') return t('common.needsInternet');
  if (problem.code === 'in_my_crops') return t('master.undoBlocked');
  return t(`errors.${problem.code}`, { defaultValue: problem.message });
}

function dayAndTime(iso: string, t: TFunction): string {
  const moment = new Date(iso);
  return `${formatDay(toIsoDate(moment), t)} · ${moment.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}`;
}

const adminStatusTone: Record<AdminStatus, 'green' | 'beige' | 'orange' | 'red'> = {
  Active: 'green',
  Pending: 'orange',
  Declined: 'red',
  Deactivated: 'beige',
};
const linkStatusTone: Record<LinkStatus, 'green' | 'beige' | 'red'> = {
  Unused: 'green',
  Used: 'beige',
  Cancelled: 'red',
  Expired: 'red',
};

export default function AdminControlScreen() {
  const { t } = useTranslation();
  const [view, setView] = useState<Section>('verify');
  const [data, setData] = useState<Data | null>(null);
  const [offline, setOffline] = useState(false);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([loadAdmins(), loadInviteLinks(), loadChangeLog()])
      .then(([admins, invites, changes]) => {
        setData({ admins, invites, changes });
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, []);
  useFocusEffect(load);

  async function sendInviteLink() {
    setSending(true);
    setSendError(null);
    try {
      const link = await createInviteLink();
      load();
      await shareInviteLink(link, t('master.inviteMessage'));
    } catch (problem) {
      setSendError(problemText(problem, t));
    } finally {
      setSending(false);
    }
  }

  const pending = data?.admins.filter((admin) => admin.admin_status === 'Pending') ?? [];
  const unused = data?.invites.filter((link) => link.status === 'Unused') ?? [];

  const sendButton = (
    <>
      <BigButton
        variant="secondary"
        label={sending ? t('auth.pleaseWait') : t('master.sendInviteLink')}
        onPress={sendInviteLink}
        disabled={sending}
      />
      {sendError ? <ErrorText text={sendError} /> : null}
    </>
  );

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <Tag label={t('masterAdmin.badge')} tone="beige" />
        <AppText variant="title" accessibilityRole="header">
          {t('master.adminControl')}
        </AppText>
        <ChoiceChips
          accessibilityLabel={t('master.adminControl')}
          options={[
            { value: 'verify', label: t('master.verifyCount', { count: pending.length }) },
            { value: 'admins', label: t('master.admins') },
            { value: 'invites', label: t('master.invites') },
            { value: 'changes', label: t('master.changeLog') },
          ]}
          selected={view}
          onChange={setView}
        />

        {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
        {data === null ? (
          offline ? null : <AppText muted>{t('common.loading')}</AppText>
        ) : view === 'verify' ? (
          <>
            {sendButton}
            <SectionLabel text={t('master.waiting')} />
            {pending.length === 0 ? <AppText muted>{t('master.noPending')}</AppText> : null}
            {pending.map((admin) => (
              <PendingAdminCard key={admin.user_id} admin={admin} onChanged={load} />
            ))}
            <SectionLabel text={t('master.recentChanges')} />
            {data.changes.length === 0 ? <AppText muted>{t('master.noChanges')}</AppText> : null}
            {data.changes.slice(0, RECENT_CHANGES).map((entry) => (
              <ChangeCard key={entry.log_id} entry={entry} onChanged={load} />
            ))}
            {unused.map((link) => (
              <InviteCard key={link.invite_id} link={link} onChanged={load} />
            ))}
          </>
        ) : view === 'admins' ? (
          <>
            {data.admins.length === 0 ? <AppText muted>{t('master.noAdmins')}</AppText> : null}
            {data.admins.map((admin) => (
              <AdminCard key={admin.user_id} admin={admin} onChanged={load} />
            ))}
          </>
        ) : view === 'invites' ? (
          <>
            {sendButton}
            {data.invites.length === 0 ? <AppText muted>{t('master.noInvites')}</AppText> : null}
            {data.invites.map((link) => (
              <InviteCard key={link.invite_id} link={link} onChanged={load} />
            ))}
          </>
        ) : (
          <>
            {data.changes.length === 0 ? <AppText muted>{t('master.noChanges')}</AppText> : null}
            {data.changes.map((entry) => (
              <ChangeCard key={entry.log_id} entry={entry} onChanged={load} />
            ))}
          </>
        )}
      </Screen>
    </View>
  );
}

/** "Municipal Agriculturist · Talisay City Agriculture Office" */
function AdminWho({ admin }: { admin: AdminAccount }) {
  const work = [admin.position, admin.office_or_organization].filter(Boolean).join(' · ');
  return (
    <View style={{ gap: 2 }}>
      <AppText variant="heading">{admin.name}</AppText>
      {work ? (
        <AppText variant="small" muted>
          {work}
        </AppText>
      ) : null}
      {admin.affiliation ? (
        <AppText variant="small" muted>
          {admin.affiliation}
          {admin.prc_number ? ` · PRC ${admin.prc_number}` : ''}
        </AppText>
      ) : null}
    </View>
  );
}

function PendingAdminCard({ admin, onChanged }: { admin: AdminAccount; onChanged: () => void }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: (userId: string) => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action(admin.user_id);
      onChanged();
    } catch (problem) {
      setError(problemText(problem, t));
      onChanged();
    } finally {
      setBusy(false);
    }
  }

  function confirmDecline() {
    // wf_14a
    Alert.alert(t('master.declineTitle', { name: admin.name }), t('master.declineBody'), [
      { text: t('common.cancel'), style: 'cancel' },
      { text: t('master.decline'), style: 'destructive', onPress: () => void run(declineAdmin) },
    ]);
  }

  return (
    <Card>
      <AdminWho admin={admin} />
      <AppText variant="small" muted>
        {admin.phone_number}
        {admin.upgraded_from_farmer ? ` · ${t('master.wasFarmer')}` : ''}
      </AppText>
      {error ? <ErrorText text={error} /> : null}
      <View style={styles.buttons}>
        <View style={{ flex: 1 }}>
          <BigButton variant="secondary" label={t('master.decline')} onPress={confirmDecline} disabled={busy} />
        </View>
        <View style={{ flex: 1 }}>
          <BigButton label={t('master.verify')} onPress={() => void run(verifyAdmin)} disabled={busy} />
        </View>
      </View>
    </Card>
  );
}

function AdminCard({ admin, onChanged }: { admin: AdminAccount; onChanged: () => void }) {
  const { t } = useTranslation();
  const [deactivating, setDeactivating] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function confirmDeactivate() {
    Alert.alert(t('master.deactivateTitle', { name: admin.name }), t('master.deactivateConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('master.deactivate'),
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          setError(null);
          try {
            await deactivateAdmin(admin.user_id, reason);
            setDeactivating(false);
            onChanged();
          } catch (problem) {
            setError(problemText(problem, t));
          } finally {
            setBusy(false);
          }
        },
      },
    ]);
  }

  return (
    <Card>
      <View style={styles.titleRow}>
        <View style={{ flexShrink: 1 }}>
          <AdminWho admin={admin} />
        </View>
        <Tag label={t(`master.adminStatus.${admin.admin_status.toLowerCase()}`)} tone={adminStatusTone[admin.admin_status]} />
      </View>
      <AppText variant="small" muted>
        {admin.phone_number}
      </AppText>
      {admin.admin_status === 'Deactivated' && admin.deactivation_reason ? (
        <AppText variant="small">{t('suggest.reason', { reason: admin.deactivation_reason })}</AppText>
      ) : null}
      {error ? <ErrorText text={error} /> : null}
      {admin.admin_status === 'Active' ? (
        deactivating ? (
          <>
            <TextField label={t('master.reason')} value={reason} onChangeText={setReason} maxLength={300} multiline />
            <BigButton label={t('master.deactivate')} onPress={confirmDeactivate} disabled={busy} />
            <BigButton variant="link" label={t('common.cancel')} onPress={() => setDeactivating(false)} disabled={busy} />
          </>
        ) : (
          <BigButton variant="secondary" label={t('master.deactivate')} onPress={() => setDeactivating(true)} />
        )
      ) : null}
    </Card>
  );
}

function InviteCard({ link, onChanged }: { link: InviteLink; onChanged: () => void }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function confirmCancel() {
    Alert.alert(t('master.cancelLinkTitle'), t('master.cancelLinkBody'), [
      { text: t('common.no'), style: 'cancel' },
      {
        text: t('master.cancelLink'),
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          setError(null);
          try {
            await cancelInviteLink(link.invite_id);
          } catch (problem) {
            setError(problemText(problem, t));
          } finally {
            setBusy(false);
            onChanged();
          }
        },
      },
    ]);
  }

  const status = t(`master.linkStatus.${link.status.toLowerCase()}`);
  const detail =
    link.status === 'Unused'
      ? `${status} · ${t('master.expiresIn', { count: link.days_left })}`
      : `${status} · ${t('master.sentOn', { date: formatDay(toIsoDate(new Date(link.created_at)), t) })}`;

  return (
    <Card>
      <View style={styles.titleRow}>
        <View style={{ flexShrink: 1, gap: 2 }}>
          <AppText variant="heading">
            {link.invitee_name ? t('master.inviteFor', { name: link.invitee_name }) : t('master.inviteNewAdmin')}
          </AppText>
          <AppText variant="small" muted>
            {detail}
          </AppText>
        </View>
        <Tag label={status} tone={linkStatusTone[link.status]} />
      </View>
      {error ? <ErrorText text={error} /> : null}
      {link.status === 'Unused' ? (
        <View style={styles.buttons}>
          <View style={{ flex: 1 }}>
            <BigButton variant="secondary" label={t('master.cancelLink')} onPress={confirmCancel} disabled={busy} />
          </View>
          <View style={{ flex: 1 }}>
            <BigButton
              label={t('master.shareAgain')}
              onPress={() => void shareInviteLink(link, t('master.inviteMessage'))}
              disabled={busy}
            />
          </View>
        </View>
      ) : null}
    </Card>
  );
}

/** Crop fields as the Edit Crop screen names them. */
const FIELD_LABEL: Record<string, string> = {
  crop_type: 'search.type',
  best_season: 'crop.bestSeason',
  planting_season_start: 'crop.plantingStarts',
  days_to_harvest: 'admin.field.daysToHarvest',
  is_hidden: 'admin.hidden',
  photo_source: 'admin.field.photoSource',
};

function shownValue(value: unknown, t: TFunction): string {
  if (value === null || value === undefined || value === '') return '-';
  if (typeof value === 'boolean') return value ? t('common.yes') : t('common.no');
  if (Array.isArray(value)) return value.length ? value.join(', ') : '-';
  const text = String(value);
  return text.length > 60 ? `${text.slice(0, 57)}...` : text;
}

function ChangeCard({ entry, onChanged }: { entry: ChangeLogEntry; onChanged: () => void }) {
  const { t } = useTranslation();
  const [undoing, setUndoing] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function confirmUndo() {
    Alert.alert(t('master.undo'), t('master.undoConfirm'), [
      { text: t('common.cancel'), style: 'cancel' },
      {
        text: t('master.undo'),
        style: 'destructive',
        onPress: async () => {
          setBusy(true);
          setError(null);
          try {
            await undoChange(entry.log_id, reason);
            setUndoing(false);
            onChanged();
          } catch (problem) {
            setError(problemText(problem, t));
          } finally {
            setBusy(false);
          }
        },
      },
    ]);
  }

  return (
    <Card>
      <View style={styles.titleRow}>
        <AppText variant="heading" style={{ flexShrink: 1 }}>
          {t(`master.action.${entry.action}`, { admin: entry.admin_name, crop: entry.crop_name })}
        </AppText>
        {entry.undone ? <Tag label={t('master.undone')} tone="beige" /> : null}
      </View>
      {entry.changes.map((change) => (
        <AppText key={change.field} variant="small">
          {`${t(FIELD_LABEL[change.field] ?? `admin.field.${change.field}`, { defaultValue: change.field })}: ${shownValue(change.old, t)} → ${shownValue(change.new, t)}`}
        </AppText>
      ))}
      <AppText variant="small" muted>
        {dayAndTime(entry.changed_at, t)}
      </AppText>
      {entry.undone && entry.undo_reason ? (
        <AppText variant="small">{t('suggest.reason', { reason: entry.undo_reason })}</AppText>
      ) : null}
      {entry.action === 'undo' && entry.undo_reason ? (
        <AppText variant="small">{t('suggest.reason', { reason: entry.undo_reason })}</AppText>
      ) : null}
      {error ? <ErrorText text={error} /> : null}
      {entry.can_undo ? (
        undoing ? (
          <>
            <TextField label={t('master.reason')} value={reason} onChangeText={setReason} maxLength={300} multiline />
            <BigButton label={t('master.undo')} onPress={confirmUndo} disabled={busy} />
            <BigButton variant="link" label={t('common.cancel')} onPress={() => setUndoing(false)} disabled={busy} />
          </>
        ) : (
          <BigButton variant="secondary" label={t('master.undo')} onPress={() => setUndoing(true)} />
        )
      ) : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  buttons: { flexDirection: 'row', gap: spacing.sm },
  titleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
});
