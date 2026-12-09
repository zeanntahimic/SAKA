/**
 * Log In / Sign Up (wireframes wf_01 and wf_01b, UC1). Look: Figma draft frame "01 Welcome – Log In / Sign Up".
 *
 * Log In: mobile number -> "Send code" -> verify screen.
 * Sign Up: mobile number + farm location + optional SMS alerts + Terms -> "Create account" -> verify screen.
 * The backend (backend/business/auth.py) checks everything again and sends the SMS code.
 */
import { Image } from 'expo-image';
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { setStatusBarStyle } from 'expo-status-bar';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ScrollView, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { Checkbox } from '@/components/Checkbox';
import { ChoiceChips } from '@/components/ChoiceChips';
import { DevTestLogin } from '@/components/DevTestLogin';
import { ErrorText } from '@/components/ErrorText';
import { SegmentedControl } from '@/components/SegmentedControl';
import { SelectField } from '@/components/SelectField';
import { FieldLabel, TextField } from '@/components/TextField';
import { colors, headerGradient, spacing } from '@/components/theme';
import { ApiError, apiPost } from '@/lib/api';
import { supabase } from '@/lib/supabase';
import { useSettings } from '@/state/settings';

type Mode = 'login' | 'signup';
type Location = { psgc_code: string; province: string; city_municipality: string };
type ErrorField = 'phone' | 'location' | 'terms' | 'form';

/** Which part of the form a backend error belongs to. */
function fieldFor(code: string): ErrorField {
  if (code === 'invalid_phone' || code === 'no_account' || code === 'has_account') return 'phone';
  if (code === 'location_required') return 'location';
  if (code === 'terms_required') return 'terms';
  return 'form';
}

export default function LoginScreen() {
  const { t } = useTranslation();
  const { language, setLanguage } = useSettings();
  const insets = useSafeAreaInsets();
  const params = useLocalSearchParams<{ mode?: string }>();

  // "Sign Up" from an account-only prompt opens the Sign Up tab.
  const [mode, setMode] = useState<Mode>(params.mode === 'signup' ? 'signup' : 'login');
  // "Sign Up" at the end of the guest Quick Tour comes back here with mode=signup
  // (React's "adjust state when a prop changes" pattern, without an effect).
  const [modeParam, setModeParam] = useState(params.mode);
  if (params.mode !== modeParam) {
    setModeParam(params.mode);
    if (params.mode === 'signup') setMode('signup');
  }
  const [digits, setDigits] = useState(''); // the 10 digits after +63, e.g. "9171234567"
  const [province, setProvince] = useState<string | null>(null);
  const [psgcCode, setPsgcCode] = useState<string | null>(null);
  const [smsAlerts, setSmsAlerts] = useState(false);
  const [termsAccepted, setTermsAccepted] = useState(false);

  const [locations, setLocations] = useState<Location[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ field: ErrorField; text: string } | null>(null);

  // White status bar text on the green header while this screen is showing.
  useFocusEffect(
    useCallback(() => {
      setStatusBarStyle('light');
      return () => setStatusBarStyle('dark');
    }, []),
  );

  // Farm locations come from the "locations" table (guests may read it).
  useEffect(() => {
    if (mode !== 'signup' || locations) return;
    supabase
      .from('locations')
      .select('psgc_code, province, city_municipality')
      .order('city_municipality')
      .then(({ data }) => {
        const rows = data ?? [];
        setLocations(rows);
        // With only one province in the list (Cebu for now), choose it already.
        const provinceNames = [...new Set(rows.map((row) => row.province))];
        if (provinceNames.length === 1) setProvince(provinceNames[0]);
      });
  }, [mode, locations]);

  const provinces = useMemo(() => [...new Set((locations ?? []).map((l) => l.province))], [locations]);
  const cities = (locations ?? []).filter((l) => l.province === province);

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
  }

  function showError(code: string) {
    setError({ field: fieldFor(code), text: t(`errors.${code}`, { defaultValue: t('errors.unknown') }) });
  }

  async function submit() {
    setError(null);
    const phone = `+63${digits}`;

    // Quick checks first, so the farmer does not wait for the internet to hear about them.
    if (!/^9\d{9}$/.test(digits)) return showError('invalid_phone');
    if (mode === 'signup' && !psgcCode) return showError('location_required');
    if (mode === 'signup' && !termsAccepted) return showError('terms_required');

    setBusy(true);
    try {
      if (mode === 'signup') {
        await apiPost('/auth/sign-up', {
          phone_number: phone,
          psgc_code: psgcCode,
          sms_alerts: smsAlerts,
          terms_accepted: termsAccepted,
          language,
        });
      } else {
        await apiPost('/auth/request-otp', { phone_number: phone, purpose: 'login' });
      }
      router.push({ pathname: '/guest/verify', params: { phone, purpose: mode } });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'locked') {
        // Locked after 5 wrong codes: the verify screen shows the countdown (wireframe wf_16).
        router.push({
          pathname: '/guest/verify',
          params: { phone, purpose: mode, lockedUntil: String(err.details.locked_until ?? '') },
        });
      } else {
        showError(err instanceof ApiError ? err.code : 'unknown');
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <ScrollView
      style={styles.page}
      contentContainerStyle={{ paddingBottom: insets.bottom + spacing.xl }}
      keyboardShouldPersistTaps="handled">
      {/* Green header: logo, name, tagline, language */}
      <View style={[styles.header, { paddingTop: insets.top + spacing.sm }]}>
        <View style={{ gap: spacing.xs }}>
          <Image
            source={require('../../../assets/brand/saka_logo_white.svg')}
            style={styles.logo}
            contentFit="contain"
            accessible
            accessibilityLabel={t('common.appName')}
          />
          <AppText variant="small" style={styles.onGreenFaint}>
            {t('app.subtitle')}
          </AppText>
        </View>

        <AppText variant="title" accessibilityRole="header" style={styles.onGreen}>
          {t('app.tagline')}
        </AppText>

        <ChoiceChips
          tone="onDark"
          accessibilityLabel={t('settings.language')}
          options={[
            { value: 'English', label: t('language.english') },
            { value: 'Cebu-Bisaya', label: t('language.cebuano') },
          ]}
          selected={language}
          onChange={setLanguage}
        />
      </View>

      <View style={styles.body}>
        <Card>
          <SegmentedControl
            accessibilityLabel={t('login.logInOrSignUp')}
            options={[
              { value: 'login', label: t('welcome.logIn') },
              { value: 'signup', label: t('welcome.signUp') },
            ]}
            selected={mode}
            onChange={switchMode}
          />

          <TextField
            label={t('auth.phoneLabel')}
            prefix="+63"
            placeholder={t('auth.phonePlaceholderAfter63')}
            keyboardType="number-pad"
            textContentType="telephoneNumber"
            autoComplete="tel"
            maxLength={10}
            value={digits}
            // Keep digits only, and drop a leading 0 ("0917..." becomes "917...").
            onChangeText={(text) => setDigits(text.replace(/\D/g, '').replace(/^0/, ''))}
            error={error?.field === 'phone' ? error.text : null}
          />

          {mode === 'signup' ? (
            <>
              <View style={{ gap: spacing.xs + 2 }}>
                <FieldLabel text={t('signup.farmLocation')} />
                {locations === null ? (
                  <AppText muted>{t('auth.loadingLocations')}</AppText>
                ) : (
                  <View style={styles.locationRow}>
                    <SelectField
                      label={t('signup.province')}
                      placeholder={t('signup.province')}
                      cancelLabel={t('common.cancel')}
                      options={provinces.map((p) => ({ value: p, label: p }))}
                      selected={province}
                      onChange={(p) => {
                        setProvince(p);
                        setPsgcCode(null);
                      }}
                    />
                    <SelectField
                      label={t('signup.cityMunicipality')}
                      placeholder={t('signup.cityMunicipality')}
                      cancelLabel={t('common.cancel')}
                      options={cities.map((c) => ({ value: c.psgc_code, label: c.city_municipality }))}
                      selected={psgcCode}
                      onChange={setPsgcCode}
                      disabled={!province}
                    />
                  </View>
                )}
                {error?.field === 'location' ? <ErrorText text={error.text} /> : null}
              </View>

              <View>
                <Checkbox
                  label={t('auth.smsAlerts')}
                  hint={t('auth.smsAlertsHint')}
                  checked={smsAlerts}
                  onChange={setSmsAlerts}
                />
                <Checkbox label={t('signup.acceptTerms')} checked={termsAccepted} onChange={setTermsAccepted} />
                {error?.field === 'terms' ? <ErrorText text={error.text} /> : null}
              </View>
            </>
          ) : null}

          {error?.field === 'form' ? <ErrorText text={error.text} /> : null}

          <BigButton
            label={busy ? t('auth.pleaseWait') : mode === 'signup' ? t('signup.create') : t('auth.sendCode')}
            onPress={submit}
            disabled={busy}
          />
        </Card>

        <BigButton variant="link" label={t('welcome.continueAsGuest')} onPress={() => router.push('/guest/browse')} />
        {/* Admin sign-up only through a Master Admin's invite link, pasted here (UC1, C35). */}
        <BigButton variant="link" label={t('adminSignup.haveInvite')} onPress={() => router.push('/guest/invite')} />

        {/* TEMPORARY, development only: see src/components/DevTestLogin.tsx. */}
        <DevTestLogin />
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.background },
  header: {
    backgroundImage: headerGradient,
    paddingHorizontal: spacing.md + 6,
    paddingBottom: 72, // the green continues behind the top of the card, like the design
    gap: spacing.md,
  },
  logo: { width: 161, height: 48 }, // SAKA logo (plant + name), same shape as the file: 221.3 x 66
  onGreen: { color: colors.onPrimary },
  onGreenFaint: { color: colors.onPrimary, opacity: 0.85 },
  body: { marginTop: -56, paddingHorizontal: spacing.md, gap: spacing.sm },
  locationRow: { flexDirection: 'row', gap: spacing.sm },
});
