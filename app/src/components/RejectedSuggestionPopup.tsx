/**
 * Rejected crop suggestion pop-up (UC7, CLAUDE.md "Suggest a Crop"): shown when the farmer opens the app
 * after an admin rejected their suggestion, even if suggestion_results notifications are off.
 * It cannot be closed until the farmer taps "Noted!"; then the suggestion is deleted (backend).
 * Several rejected suggestions are shown one after another.
 * Checked when the farmer screens open and each time the app comes back to the front.
 * Offline: nothing is shown (it cannot be marked as noted), so the farmer is never stuck.
 */
import { useCallback, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { AppState, Modal, StyleSheet, View } from 'react-native';

import { acknowledgeRejection, loadMySuggestions, type MySuggestion } from '@/lib/suggestions';
import { useSession } from '@/state/session';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { ErrorText } from './ErrorText';
import { spacing } from './theme';

export function RejectedSuggestionPopup() {
  const { t } = useTranslation();
  const { userId } = useSession();
  const [rejected, setRejected] = useState<MySuggestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const check = useCallback(() => {
    if (!userId) return;
    loadMySuggestions(userId)
      .then((rows) => setRejected(rows.filter((row) => row.status === 'Rejected').reverse())) // oldest first
      .catch(() => {}); // offline: try again next time
  }, [userId]);

  useEffect(() => {
    check();
    const listener = AppState.addEventListener('change', (state) => {
      if (state === 'active') check();
    });
    return () => listener.remove();
  }, [check]);

  const current = rejected[0];

  async function noted() {
    if (!current) return;
    setBusy(true);
    setError(null);
    try {
      await acknowledgeRejection(current.suggestion_id);
      setRejected((rows) => rows.slice(1));
    } catch {
      setError(t('common.needsInternet'));
    } finally {
      setBusy(false);
    }
  }

  return (
    // onRequestClose does nothing: the Android back button does not close it, only "Noted!" does.
    <Modal visible={!!current} transparent animationType="fade" onRequestClose={() => {}}>
      <View style={styles.backdrop}>
        {current ? (
          <Card>
            <AppText variant="heading" accessibilityRole="alert">
              {t('suggest.rejectedPopup', { crop: current.crop_name })}
            </AppText>
            {current.rejection_reason ? <AppText>{t('suggest.reason', { reason: current.rejection_reason })}</AppText> : null}
            {error ? <ErrorText text={error} /> : null}
            <BigButton label={t('suggest.noted')} onPress={noted} disabled={busy} />
          </Card>
        ) : null}
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(22, 48, 30, 0.45)', justifyContent: 'center', padding: spacing.md },
});
