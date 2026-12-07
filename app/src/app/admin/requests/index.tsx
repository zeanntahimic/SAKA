/**
 * Crop Requests (wireframe wf_12, UC7): crops suggested by farmers, in Pending and Reviewed tabs.
 * Suggestions with the same name are one card, "Suggested by N farmers" (docs/changes-from-labs.md C21).
 *   * Reject: a box for the reason (optional) opens inside the card; "Send rejection" tells every farmer.
 *   * Approve and add: opens the Add Crop form with the name filled in; the request is approved only when
 *     the crop is saved (C22).
 * Read and changed through the backend (backend/business/suggestions.py).
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ErrorText } from '@/components/ErrorText';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { SegmentedControl } from '@/components/SegmentedControl';
import { Tag } from '@/components/Tag';
import { TextField } from '@/components/TextField';
import { colors, radii, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { loadCropRequests, rejectCropRequest, type CropRequest } from '@/lib/cropRequests';
import { toIsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { statusKey } from '@/lib/suggestions';

type Tab = 'pending' | 'reviewed';

export default function CropRequestsScreen() {
  const { t } = useTranslation();
  const [data, setData] = useState<{ pending: CropRequest[]; reviewed: CropRequest[] } | null>(null);
  const [offline, setOffline] = useState(false);
  const [tab, setTab] = useState<Tab>('pending');

  const load = useCallback(() => {
    loadCropRequests()
      .then((result) => {
        setData(result);
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, []);
  useFocusEffect(load);

  const shown = data ? data[tab] : [];

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Screen>
        <Tag label={t('admin.badge')} tone="beige" />
        <AppText variant="title" accessibilityRole="header">
          {t('admin.suggestedCrops')}
        </AppText>
        <SegmentedControl
          accessibilityLabel={t('admin.suggestedCrops')}
          options={[
            { value: 'pending', label: t('admin.pendingCount', { count: data?.pending.length ?? 0 }) },
            { value: 'reviewed', label: t('admin.reviewed') },
          ]}
          selected={tab}
          onChange={setTab}
        />

        {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
        {data === null && !offline ? (
          <AppText muted>{t('common.loading')}</AppText>
        ) : data !== null && shown.length === 0 ? (
          <AppText muted>{t('admin.noSuggestions')}</AppText>
        ) : tab === 'pending' ? (
          shown.map((request) => <PendingCard key={request.suggestion_ids[0]} request={request} onChanged={load} />)
        ) : (
          shown.map((request) => <ReviewedCard key={request.suggestion_ids.join(',')} request={request} />)
        )}
      </Screen>
    </View>
  );
}

/** "Suggested by 3 farmers · first on Oct 18" */
function suggestedBy(request: CropRequest, t: ReturnType<typeof useTranslation>['t']) {
  return t('admin.suggestedBy', {
    count: request.farmers,
    date: formatDay(toIsoDate(new Date(request.first_submitted_at)), t),
  });
}

function PendingCard({ request, onChanged }: { request: CropRequest; onChanged: () => void }) {
  const { t } = useTranslation();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function sendRejection() {
    setBusy(true);
    setError(null);
    try {
      await rejectCropRequest(request.suggestion_ids, reason);
      onChanged();
    } catch (problem) {
      const code = problem instanceof ApiError ? problem.code : 'unknown';
      setError(
        code === 'already_reviewed'
          ? t('admin.alreadyReviewed')
          : code === 'network'
            ? t('common.needsInternet')
            : t('errors.unknown'),
      );
      if (code === 'already_reviewed') onChanged();
    } finally {
      setBusy(false);
    }
  }

  function approveAndAdd() {
    router.push({
      pathname: '/admin/requests/add',
      params: { name: request.crop_name, suggestionIds: request.suggestion_ids.join(',') },
    });
  }

  return (
    <Card>
      <AppText variant="heading">{request.crop_name}</AppText>
      <AppText variant="small" muted>
        {suggestedBy(request, t)}
      </AppText>
      {request.notes.map((note, index) => (
        <View key={index} style={styles.note}>
          <AppText variant="small">&quot;{note}&quot;</AppText>
        </View>
      ))}

      {rejecting ? (
        <>
          <AppText variant="small" style={{ fontWeight: '700' }}>
            {t('admin.rejectTitle', { crop: request.crop_name })}
          </AppText>
          <TextField label={t('admin.rejectReason')} value={reason} onChangeText={setReason} maxLength={300} multiline />
          {error ? <ErrorText text={error} /> : null}
          <BigButton label={t('admin.sendRejection')} onPress={sendRejection} disabled={busy} />
          <BigButton variant="link" label={t('common.cancel')} onPress={() => setRejecting(false)} disabled={busy} />
        </>
      ) : (
        <View style={styles.buttons}>
          <View style={{ flex: 1 }}>
            <BigButton variant="secondary" label={t('admin.reject')} onPress={() => setRejecting(true)} />
          </View>
          <View style={{ flex: 1 }}>
            <BigButton label={t('admin.approveAndAdd')} onPress={approveAndAdd} />
          </View>
        </View>
      )}
    </Card>
  );
}

function ReviewedCard({ request }: { request: CropRequest }) {
  const { t } = useTranslation();
  const detail =
    request.status === 'Approved'
      ? t('suggest.addedToList')
      : request.rejection_reason
        ? t('suggest.reason', { reason: request.rejection_reason })
        : null;
  return (
    <Card>
      <View style={styles.titleRow}>
        <AppText variant="heading" style={{ flexShrink: 1 }}>
          {request.crop_name}
        </AppText>
        <Tag label={t(statusKey[request.status])} tone={request.status === 'Approved' ? 'green' : 'red'} />
      </View>
      <AppText variant="small" muted>
        {suggestedBy(request, t)}
      </AppText>
      {detail ? <AppText variant="small">{detail}</AppText> : null}
    </Card>
  );
}

const styles = StyleSheet.create({
  note: { padding: spacing.sm, borderRadius: radii.input, borderWidth: 1, borderColor: colors.border },
  buttons: { flexDirection: 'row', gap: spacing.sm },
  titleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: spacing.sm },
});
