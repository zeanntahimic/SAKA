/**
 * DEVELOPMENT ONLY: one tap to log in with the Supabase test phone number, so the team can open the
 * farmer screens without typing the number and code every time. It runs the real UC1 steps
 * (ask for a code, then verify it), so the account, roles and database rules are real.
 *
 * Shown only when both are true:
 *   - the app runs in development (__DEV__); a real app build never shows it, and
 *   - app/.env.local sets EXPO_PUBLIC_DEV_TEST_PHONE (e.g. +639171234567) and EXPO_PUBLIC_DEV_TEST_CODE.
 * A second button logs in as the test admin when EXPO_PUBLIC_DEV_TEST_ADMIN_PHONE is set too
 * (that number must also be a Supabase test number with the same code).
 * Remove before release.
 */
import { useState } from 'react';
import { View } from 'react-native';

import { ApiError, apiPost } from '@/lib/api';
import { supabase } from '@/lib/supabase';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { ErrorText } from './ErrorText';
import { colors, radius, spacing } from './theme';

const TEST_PHONE = process.env.EXPO_PUBLIC_DEV_TEST_PHONE;
const TEST_ADMIN_PHONE = process.env.EXPO_PUBLIC_DEV_TEST_ADMIN_PHONE;
const TEST_CODE = process.env.EXPO_PUBLIC_DEV_TEST_CODE;

export function DevTestLogin() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!__DEV__ || !TEST_PHONE || !TEST_CODE) return null;

  async function logIn(phone: string) {
    setBusy(true);
    setError(null);
    try {
      try {
        await apiPost('/auth/request-otp', { phone_number: phone, purpose: 'login' });
      } catch (err) {
        // A code was asked for less than 60 seconds ago: the test code still works, so go on.
        if (!(err instanceof ApiError && err.code === 'resend_too_soon')) throw err;
      }
      const tokens = await apiPost<{ access_token: string; refresh_token: string }>('/auth/verify-otp', {
        phone_number: phone,
        code: TEST_CODE,
      });
      await supabase.auth.setSession(tokens); // the app then opens the farmer screens by itself
    } catch (err) {
      setError(err instanceof ApiError ? `${err.code}: ${err.message}` : String(err));
      setBusy(false);
    }
  }

  return (
    <View
      style={{
        gap: spacing.sm,
        padding: spacing.md,
        borderRadius: radius,
        borderWidth: 1,
        borderStyle: 'dashed',
        borderColor: colors.borderLight,
      }}>
      <AppText variant="small" muted>
        Developer only (not in the real app): log in with the test number {TEST_PHONE}.
      </AppText>
      <BigButton variant="secondary" label={busy ? 'Logging in...' : 'Test log in'} onPress={() => logIn(TEST_PHONE)} disabled={busy} />
      {TEST_ADMIN_PHONE ? (
        <BigButton
          variant="secondary"
          label={busy ? 'Logging in...' : 'Test log in (admin)'}
          onPress={() => logIn(TEST_ADMIN_PHONE)}
          disabled={busy}
        />
      ) : null}
      {error ? <ErrorText text={error} /> : null}
    </View>
  );
}
