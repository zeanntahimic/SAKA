/**
 * My Suggestions (wireframes wf_08 and wf_08a, UC7): the "Suggest a crop" form, the "Suggestion sent"
 * pop-up, and the farmer's own suggestions with their status (Pending / Approved / Rejected + reason).
 * Opened from "Suggest a crop" on Home. A crop that is already in SAKA is shown instead of being suggested.
 * Several farmers may suggest the same crop (docs/changes-from-labs.md C25).
 */
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Modal, Pressable, StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { OfflineBanner } from '@/components/OfflineBanner';
import { Screen } from '@/components/Screen';
import { Tag } from '@/components/Tag';
import { TextField } from '@/components/TextField';
import { cardShadow, colors, minTouchSize, radii, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { toIsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import {
  loadMySuggestions,
  sendSuggestion,
  statusKey,
  suggestErrorKey,
  type MySuggestion,
  type SuggestionStatus,
} from '@/lib/suggestions';
import { useSession } from '@/state/session';

const statusTone: Record<SuggestionStatus, 'beige' | 'green' | 'red'> = {
  Pending: 'beige',
  Approved: 'green',
  Rejected: 'red',
};

export default function MySuggestionsScreen() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [items, setItems] = useState<MySuggestion[] | null>(null);
  const [offline, setOffline] = useState(false);

  const [cropName, setCropName] = useState('');
  const [notes, setNotes] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [existingCropId, setExistingCropId] = useState<number | null>(null); // "already in SAKA": show it
  const [sentName, setSentName] = useState<string | null>(null); // the "Suggestion sent" pop-up

  const load = useCallback(() => {
    if (!userId) return;
    loadMySuggestions(userId)
      .then((rows) => {
        setItems(rows);
        setOffline(false);
      })
      .catch(() => setOffline(true));
  }, [userId]);

  useFocusEffect(load);

  async function send() {
    setError(null);
    setExistingCropId(null);
    if (!cropName.trim()) {
      setError(t('suggest.nameRequired'));
      return;
    }
    setSending(true);
    try {
      const { suggestion } = await sendSuggestion(cropName, notes);
      setSentName(suggestion.crop_name);
      setCropName('');
      setNotes('');
      load();
    } catch (problem) {
      const code = problem instanceof ApiError ? problem.code : 'unknown';
      setError(t(suggestErrorKey[code] ?? 'errors.unknown'));
      if (code === 'crop_exists' && problem instanceof ApiError) setExistingCropId(Number(problem.details.crop_id));
    } finally {
      setSending(false);
    }
  }

  return (
    <Screen>
      <BackHeader title={t('suggest.mySuggestions')} />

      <Card>
        <AppText variant="heading" accessibilityRole="header">
          {t('suggest.title')}
        </AppText>
        <AppText muted>{t('suggest.intro')}</AppText>
        <TextField
          label={t('suggest.cropName')}
          value={cropName}
          onChangeText={setCropName}
          maxLength={80}
          autoCapitalize="words"
          returnKeyType="next"
          error={error}
        />
        {existingCropId !== null ? (
          <BigButton
            variant="secondary"
            label={t('suggest.seeCrop')}
            onPress={() => router.push({ pathname: '/farmer/crops/[id]', params: { id: String(existingCropId) } })}
          />
        ) : null}
        <TextField label={t('suggest.notes')} value={notes} onChangeText={setNotes} maxLength={300} multiline />
        <BigButton label={t('suggest.send')} onPress={send} disabled={sending} />
      </Card>

      <AppText variant="small" muted accessibilityRole="header" style={styles.sectionLabel}>
        {t('suggest.yourSuggestions')}
      </AppText>
      {offline ? <OfflineBanner text={t('common.needsInternet')} /> : null}
      {items === null && !offline ? (
        <AppText muted>{t('common.loading')}</AppText>
      ) : items !== null && items.length === 0 ? (
        <AppText muted>{t('suggest.empty')}</AppText>
      ) : (
        (items ?? []).map((item) => <SuggestionRow key={item.suggestion_id} item={item} />)
      )}

      <Modal visible={sentName !== null} transparent animationType="fade" onRequestClose={() => setSentName(null)}>
        <View style={styles.backdrop}>
          <Card>
            <AppText variant="heading" accessibilityRole="header" style={{ textAlign: 'center' }}>
              {t('suggest.sent')}
            </AppText>
            <AppText style={{ textAlign: 'center' }}>{t('suggest.sentBody', { crop: sentName ?? '' })}</AppText>
            <BigButton label={t('common.ok')} onPress={() => setSentName(null)} />
          </Card>
        </View>
      </Modal>
    </Screen>
  );
}

function SuggestionRow({ item }: { item: MySuggestion }) {
  const { t } = useTranslation();
  const sent = t('suggest.sentOn', { date: formatDay(toIsoDate(new Date(item.submitted_at)), t) });
  const detail =
    item.status === 'Approved'
      ? t('suggest.addedToList')
      : item.status === 'Rejected' && item.rejection_reason
        ? `${sent} · ${t('suggest.reason', { reason: item.rejection_reason })}`
        : sent;
  const cropId = item.status === 'Approved' ? item.crop_id : null;

  return (
    <Pressable
      accessibilityRole={cropId ? 'button' : undefined}
      disabled={!cropId}
      onPress={() => cropId && router.push({ pathname: '/farmer/crops/[id]', params: { id: String(cropId) } })}
      style={styles.row}>
      <View style={{ flex: 1, gap: 2 }}>
        <AppText style={{ fontWeight: '700' }}>{item.crop_name}</AppText>
        <AppText variant="small" muted>
          {detail}
        </AppText>
      </View>
      <Tag label={t(statusKey[item.status])} tone={statusTone[item.status]} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  sectionLabel: { fontWeight: '700', textTransform: 'uppercase' },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    padding: spacing.md,
    minHeight: minTouchSize,
    borderRadius: radii.card,
    backgroundColor: colors.surface,
    boxShadow: cardShadow,
  },
  backdrop: { flex: 1, backgroundColor: 'rgba(22, 48, 30, 0.45)', justifyContent: 'center', padding: spacing.md },
});
