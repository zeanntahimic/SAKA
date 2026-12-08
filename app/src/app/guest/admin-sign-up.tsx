/**
 * Admin sign up from an invite link (wireframe wf_20, UC1; CLAUDE.md section 5 "Admin sign-up").
 *
 * Fields: first and last name, affiliation (Government Personnel / Non-Government Representative /
 * Other with a text box), office or organization, position, PRC number (optional), mobile number,
 * location (docs/changes-from-labs.md C35), Push and SMS alert choices, and the responsibility checkbox.
 * "Send code" texts a code; after the right code the account waits for the Master Admin (Pending).
 * The backend checks everything again (backend/business/admin_accounts.py).
 */
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { StyleSheet, View } from 'react-native';

import { AppText } from '@/components/AppText';
import { BackHeader } from '@/components/BackHeader';
import { BigButton } from '@/components/BigButton';
import { Card } from '@/components/Card';
import { Checkbox } from '@/components/Checkbox';
import { ChoiceChips } from '@/components/ChoiceChips';
import { ErrorText } from '@/components/ErrorText';
import { Screen } from '@/components/Screen';
import { SelectField } from '@/components/SelectField';
import { Tag } from '@/components/Tag';
import { FieldLabel, TextField } from '@/components/TextField';
import { colors, radius, spacing } from '@/components/theme';
import { ApiError } from '@/lib/api';
import { adminSignUp, openInviteLink, type InviteLink } from '@/lib/masterAdmin';
import { supabase } from '@/lib/supabase';
import { useSettings } from '@/state/settings';

type Location = { psgc_code: string; province: string; city_municipality: string };
type Affiliation = 'Government Personnel' | 'Non-Government Representative' | 'Other';
type Field =
  | 'first_name'
  | 'last_name'
  | 'affiliation'
  | 'affiliation_other'
  | 'office_or_organization'
  | 'position'
  | 'phone_number'
  | 'psgc_code'
  | 'responsibility_accepted';

export default function AdminSignUpScreen() {
  const { t } = useTranslation();
  const { language } = useSettings();
  const { code } = useLocalSearchParams<{ code: string }>();

  const [link, setLink] = useState<InviteLink | null>(null);
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [affiliation, setAffiliation] = useState<Affiliation | ''>('');
  const [affiliationOther, setAffiliationOther] = useState('');
  const [office, setOffice] = useState('');
  const [position, setPosition] = useState('');
  const [prc, setPrc] = useState('');
  const [digits, setDigits] = useState(''); // the 10 digits after +63
  const [locations, setLocations] = useState<Location[] | null>(null);
  const [province, setProvince] = useState<string | null>(null);
  const [psgcCode, setPsgcCode] = useState<string | null>(null);
  const [pushAlerts, setPushAlerts] = useState(true);
  const [smsAlerts, setSmsAlerts] = useState(false);
  const [responsibility, setResponsibility] = useState(false);

  const [busy, setBusy] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<Partial<Record<Field, string>>>({});
  const [error, setError] = useState<string | null>(null);

  // The invite card ("Link expires in 5 days"), with the details the Master Admin typed, if any.
  useEffect(() => {
    if (!code) return;
    openInviteLink(code)
      .then((found) => {
        setLink(found);
        if (found.invitee_office) setOffice((old) => old || found.invitee_office || '');
        if (found.invitee_position) setPosition((old) => old || found.invitee_position || '');
      })
      .catch(() => setError(t('adminSignup.invalidLink')));
  }, [code, t]);

  // Locations, as on the farmer sign-up.
  useEffect(() => {
    supabase
      .from('locations')
      .select('psgc_code, province, city_municipality')
      .order('city_municipality')
      .then(({ data }) => {
        const rows = data ?? [];
        setLocations(rows);
        const provinceNames = [...new Set(rows.map((row) => row.province))];
        if (provinceNames.length === 1) setProvince(provinceNames[0]);
      });
  }, []);

  const provinces = useMemo(() => [...new Set((locations ?? []).map((l) => l.province))], [locations]);
  const cities = (locations ?? []).filter((l) => l.province === province);

  /** Quick checks on the phone, so the invitee does not wait for the internet to hear about them. */
  function localProblems(): Partial<Record<Field, string>> {
    const found: Partial<Record<Field, string>> = {};
    const required = t('admin.fieldError.required');
    if (!firstName.trim()) found.first_name = required;
    if (!lastName.trim()) found.last_name = required;
    if (!affiliation) found.affiliation = required;
    if (affiliation === 'Other' && !affiliationOther.trim()) found.affiliation_other = required;
    if (!office.trim()) found.office_or_organization = required;
    if (!position.trim()) found.position = required;
    if (!/^9\d{9}$/.test(digits)) found.phone_number = t('errors.invalid_phone');
    if (!psgcCode) found.psgc_code = t('errors.location_required');
    if (!responsibility) found.responsibility_accepted = required;
    return found;
  }

  async function submit() {
    setError(null);
    const found = localProblems();
    setFieldErrors(found);
    if (Object.keys(found).length > 0) return setError(t('admin.fieldsToFix'));

    const phone = `+63${digits}`;
    setBusy(true);
    try {
      const result = await adminSignUp({
        link: code,
        first_name: firstName,
        last_name: lastName,
        affiliation,
        affiliation_other: affiliation === 'Other' ? affiliationOther : null,
        office_or_organization: office,
        position,
        prc_number: prc || null,
        phone_number: phone,
        psgc_code: psgcCode ?? '',
        push_alerts: pushAlerts,
        sms_alerts: smsAlerts,
        responsibility_accepted: responsibility,
        language,
      });
      router.push({ pathname: '/guest/verify', params: { phone, purpose: result.resend_purpose } });
    } catch (problem) {
      if (problem instanceof ApiError && problem.code === 'locked') {
        router.push({
          pathname: '/guest/verify',
          params: { phone, purpose: 'login', lockedUntil: String(problem.details.locked_until ?? '') },
        });
      } else if (problem instanceof ApiError && problem.code === 'invalid_details') {
        const fields = (problem.details.fields ?? {}) as Partial<Record<Field, string>>;
        setFieldErrors(Object.fromEntries(Object.keys(fields).map((field) => [field, t('admin.fieldError.required')])));
        setError(t('admin.fieldsToFix'));
      } else if (problem instanceof ApiError && problem.code === 'network') {
        setError(t('common.needsInternet'));
      } else if (problem instanceof ApiError && problem.code.startsWith('invite_')) {
        setError(t('adminSignup.invalidLink'));
      } else {
        setError(problem instanceof ApiError ? t(`errors.${problem.code}`, { defaultValue: problem.message }) : t('errors.unknown'));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <BackHeader title={t('adminSignup.title')} />
      <Screen>
        <Card>
          <AppText variant="heading">{t('adminSignup.invited')}</AppText>
          <AppText variant="small" muted>
            {t('adminSignup.fromMaster')}
          </AppText>
          {link ? <Tag label={t('adminSignup.expiresIn', { count: link.days_left })} tone="beige" /> : null}
        </Card>

        <TextField label={t('adminSignup.firstName')} value={firstName} onChangeText={setFirstName} autoComplete="given-name" error={fieldErrors.first_name} />
        <TextField label={t('adminSignup.lastName')} value={lastName} onChangeText={setLastName} autoComplete="family-name" error={fieldErrors.last_name} />

        <View style={{ gap: spacing.xs + 2 }}>
          <FieldLabel text={t('adminSignup.affiliation')} />
          <ChoiceChips<Affiliation | ''>
            accessibilityLabel={t('adminSignup.affiliation')}
            options={[
              { value: 'Government Personnel', label: t('adminSignup.affGovernment') },
              { value: 'Non-Government Representative', label: t('adminSignup.affNonGovernment') },
              { value: 'Other', label: t('adminSignup.affOther') },
            ]}
            selected={affiliation}
            onChange={setAffiliation}
          />
          {fieldErrors.affiliation ? <ErrorText text={fieldErrors.affiliation} /> : null}
        </View>
        {affiliation === 'Other' ? (
          <TextField
            label={t('adminSignup.affOtherLabel')}
            value={affiliationOther}
            onChangeText={setAffiliationOther}
            error={fieldErrors.affiliation_other}
          />
        ) : null}

        <TextField label={t('adminSignup.position')} value={position} onChangeText={setPosition} error={fieldErrors.position} />
        <TextField label={t('adminSignup.office')} value={office} onChangeText={setOffice} error={fieldErrors.office_or_organization} />
        <TextField label={t('adminSignup.prc')} value={prc} onChangeText={setPrc} />

        <TextField
          label={t('auth.phoneLabel')}
          prefix="+63"
          placeholder={t('auth.phonePlaceholderAfter63')}
          keyboardType="number-pad"
          textContentType="telephoneNumber"
          autoComplete="tel"
          maxLength={10}
          value={digits}
          onChangeText={(value) => setDigits(value.replace(/\D/g, '').replace(/^0/, ''))}
          error={fieldErrors.phone_number}
        />

        <View style={{ gap: spacing.xs + 2 }}>
          <FieldLabel text={t('adminSignup.location')} />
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
          {fieldErrors.psgc_code ? <ErrorText text={fieldErrors.psgc_code} /> : null}
        </View>

        <View>
          <Checkbox label={t('adminSignup.pushAlerts')} hint={t('adminSignup.pushAlertsHint')} checked={pushAlerts} onChange={setPushAlerts} />
          <Checkbox label={t('auth.smsAlerts')} hint={t('auth.smsAlertsHint')} checked={smsAlerts} onChange={setSmsAlerts} />
          <Checkbox label={t('adminSignup.responsibility')} checked={responsibility} onChange={setResponsibility} />
          {fieldErrors.responsibility_accepted ? <ErrorText text={fieldErrors.responsibility_accepted} /> : null}
        </View>

        <View style={styles.note}>
          <AppText variant="small" muted>
            {t('adminSignup.nextSteps')}
          </AppText>
        </View>

        {error ? <ErrorText text={error} /> : null}
        <BigButton label={busy ? t('auth.pleaseWait') : t('auth.sendCode')} onPress={submit} disabled={busy || !code} />
      </Screen>
    </View>
  );
}

const styles = StyleSheet.create({
  locationRow: { flexDirection: 'row', gap: spacing.sm },
  note: { padding: spacing.md, borderRadius: radius, borderWidth: 1, borderColor: colors.border },
});
