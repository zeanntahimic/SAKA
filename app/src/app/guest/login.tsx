/**
 * Log In / Sign Up (wireframes wf_01 and wf_01b, UC1).
 *
 * Log In: mobile number -> "Send code" -> verify screen.
 * Sign Up: mobile number + farm location + optional SMS alerts + Terms -> "Create account" -> verify screen.
 * The backend (backend/business/auth.py) checks everything again and sends the SMS code.
 */
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BigButton } from '@/components/BigButton';
import { Checkbox } from '@/components/Checkbox';
import { DevTestLogin } from '@/components/DevTestLogin';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { TextField } from '@/components/TextField';
import { spacing } from '@/components/theme';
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

  const [mode, setMode] = useState<Mode>('login');
  const [digits, setDigits] = useState(''); // the 10 digits after +63, e.g. "9171234567"
  const [province, setProvince] = useState<string | null>(null);
  const [psgcCode, setPsgcCode] = useState<string | null>(null);
  const [smsAlerts, setSmsAlerts] = useState(false);
  const [termsAccepted, setTermsAccepted] = useState(false);

  const [locations, setLocations] = useState<Location[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ field: ErrorField; text: string } | null>(null);

  // Farm locations come from the "locations" table (guests may read it).
  useEffect(() => {
    if (mode !== 'signup' || locations) return;
    supabase
      .from('locations')
      .select('psgc_code, province, city_municipality')
      .order('city_municipality')
      .then(({ data }) => setLocations(data ?? []));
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
    <Screen>
      <View>
        <AppText variant="heading">{t('app.name')}</AppText>
        <AppText variant="small" muted>
          {t('app.subtitle')}
        </AppText>
      </View>
      <AppText variant="title">{t('app.tagline')}</AppText>

      <View style={{ gap: spacing.sm }}>
        <AppText variant="small" muted>
          {t('language.label')}
        </AppText>
        <ChoiceChips
          accessibilityLabel={t('language.label')}
          options={[
            { value: 'English', label: t('language.english') },
            { value: 'Cebu-Bisaya', label: t('language.cebuano') },
          ]}
          selected={language}
          onChange={setLanguage}
        />
      </View>

      <ChoiceChips
        accessibilityLabel={t('login.logInOrSignUp')}
        options={[
          { value: 'login', label: t('auth.logIn') },
          { value: 'signup', label: t('auth.signUp') },
        ]}
        selected={mode}
        onChange={switchMode}
      />

      <TextField
        label={t('auth.mobileNumber')}
        prefix="+63"
        placeholder={t('auth.phonePlaceholder')}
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
          <View style={{ gap: spacing.sm }}>
            <AppText variant="heading">{t('auth.farmLocation')}</AppText>
            {locations === null ? (
              <AppText muted>{t('auth.loadingLocations')}</AppText>
            ) : (
              <>
                <AppText variant="small" muted>
                  {t('auth.province')}
                </AppText>
                <ChoiceChips
                  accessibilityLabel={t('auth.province')}
                  options={provinces.map((p) => ({ value: p, label: p }))}
                  selected={province ?? ''}
                  onChange={(p) => {
                    setProvince(p);
                    setPsgcCode(null);
                  }}
                />
                {province ? (
                  <>
                    <AppText variant="small" muted>
                      {t('auth.cityMunicipality')}
                    </AppText>
                    <ChoiceChips
                      accessibilityLabel={t('auth.cityMunicipality')}
                      options={cities.map((c) => ({ value: c.psgc_code, label: c.city_municipality }))}
                      selected={psgcCode ?? ''}
                      onChange={setPsgcCode}
                    />
                  </>
                ) : null}
              </>
            )}
            {error?.field === 'location' ? <ErrorText text={error.text} /> : null}
          </View>

          <Checkbox
            label={t('auth.smsAlerts')}
            hint={t('auth.smsAlertsHint')}
            checked={smsAlerts}
            onChange={setSmsAlerts}
          />
          <Checkbox label={t('auth.terms')} checked={termsAccepted} onChange={setTermsAccepted} />
          {error?.field === 'terms' ? <ErrorText text={error.text} /> : null}
        </>
      ) : null}

      {error?.field === 'form' ? <ErrorText text={error.text} /> : null}

      <BigButton
        label={busy ? t('auth.pleaseWait') : mode === 'signup' ? t('auth.createAccount') : t('auth.sendCode')}
        onPress={submit}
        disabled={busy}
      />

      <BigButton variant="link" label={t('login.continueAsGuest')} onPress={() => router.push('/guest/browse')} />

      {/* TEMPORARY, development only: see src/components/DevTestLogin.tsx. */}
      <DevTestLogin />
    </Screen>
  );
}
