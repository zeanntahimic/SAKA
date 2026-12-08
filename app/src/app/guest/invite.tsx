/**
 * "I have an admin invite" (UC1 "Admin Signs Up Through an Invite Link"; docs/changes-from-labs.md C35).
 *
 * Expo Go cannot open saka://invite/... links, so the invitee pastes the link (or the message it came in,
 * or only the code) here. The backend checks it:
 *   * usable  -> the admin sign-up form (wf_20)
 *   * expired -> "This invite link has expired" with the sent and expiry dates (wf_21)
 *   * invalid, used or cancelled -> "This invite link is invalid, expired, or already used."
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { TextField } from '@/components/TextField';
import { colors, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { toIsoDate } from '@/lib/dates';
import { formatDay } from '@/lib/formatDay';
import { inviteCode, openInviteLink } from '@/lib/masterAdmin';

export default function InviteScreen() {
  const { t } = useTranslation();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expired, setExpired] = useState<{ sent: string; expired: string } | null>(null);

  async function check() {
    const code = inviteCode(text);
    setError(null);
    if (!code) return setError(t('adminSignup.pasteFirst'));
    setBusy(true);
    try {
      await openInviteLink(code);
      router.push({ pathname: '/guest/admin-sign-up', params: { code } });
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === 'invite_expired') {
        const day = (iso: unknown) => formatDay(toIsoDate(new Date(String(iso))), t);
        setExpired({ sent: day(problem.details.created_at), expired: day(problem.details.expires_at) });
      } else if (problem instanceof ApiError && problem.code === 'network') {
        setError(t('common.needsInternet'));
      } else {
        setError(t('adminSignup.invalidLink'));
      }
    } finally {
      setBusy(false);
    }
  }

  if (expired) {
    // wf_21
    return (
      <View style={{ flex: 1, backgroundColor: colors.background }}>
        <BackHeader title={t('adminSignup.title')} />
        <Screen>
          <View style={styles.center}>
            <AppText variant="title" accessibilityRole="header" style={{ textAlign: 'center' }}>
              {t('adminSignup.expiredTitle')}
            </AppText>
            <AppText muted style={{ textAlign: 'center' }}>
              {t('adminSignup.expiredBody')}
            </AppText>
          </View>
          <Card>
            <View style={styles.row}>
              <AppText muted>{t('adminSignup.sent')}</AppText>
              <AppText style={{ fontWeight: '700' }}>{expired.sent}</AppText>
            </View>
            <View style={styles.row}>
              <AppText muted>{t('adminSignup.expired')}</AppText>
              <AppText style={{ fontWeight: '700' }}>{expired.expired}</AppText>
            </View>
          </Card>
          <BigButton label={t('adminSignup.backToLogIn')} onPress={() => router.dismissTo('/guest/login')} />
        </Screen>
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <BackHeader title={t('adminSignup.title')} />
      <Screen>
        <AppText>{t('adminSignup.pasteHelp')}</AppText>
        <Card>
          <TextField
            label={t('adminSignup.inviteLink')}
            placeholder="saka://invite/..."
            autoCapitalize="none"
            autoCorrect={false}
            value={text}
            onChangeText={setText}
            multiline
          />
          {error ? <ErrorText text={error} /> : null}
          <BigButton label={busy ? t('auth.pleaseWait') : t('adminSignup.continue')} onPress={check} disabled={busy} />
        </Card>
      </Screen>
    </View>
  );
}

const styles = StyleSheet.create({
  center: { alignItems: 'center', gap: spacing.sm, paddingVertical: spacing.lg },
  row: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.sm },
});
