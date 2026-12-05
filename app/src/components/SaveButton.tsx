/**
 * "Save" / "Saved" on the crop details screen (UC3, wireframe wf_04 / Figma draft "04 Crop Details").
 *
 *  Guest  -> explains Saved Crops, then Sign Up / Log In (and comes back to this crop after).
 *  Not saved -> saves, following the offline_setting ("Ask me each time" asks first).
 *  Saved  -> unsaves.
 */
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Alert, Pressable, StyleSheet } from 'react-native';

import { useSavedCrops, type SaveResult } from '@/state/savedCrops';
import { useSession } from '@/state/session';

import { AccountPromptModal } from './AccountPrompt';
import { AppText } from './AppText';
import { colors, radii, spacing } from './theme';

export function SaveButton({ cropId }: { cropId: number }) {
  const { t } = useTranslation();
  const { role, offlineSetting } = useSession();
  const saved = useSavedCrops();
  const [busy, setBusy] = useState(false);
  const [promptOpen, setPromptOpen] = useState(false);

  if (role === 'master_admin') return null; // Master Admins have no farmer features
  const isSaved = saved.isSaved(cropId);

  function tell(result: SaveResult) {
    if (result === 'offline') Alert.alert(t('saved.needsInternet'));
    if (result === 'failed') Alert.alert(t('saved.failed'));
  }

  async function run(action: () => Promise<SaveResult>) {
    setBusy(true);
    tell(await action());
    setBusy(false);
  }

  function onPress() {
    if (role === 'guest') return setPromptOpen(true);
    if (isSaved) return run(() => saved.unsave(cropId));

    // TODO(team): CLAUDE.md says "not enough storage -> saved without offline access". Checking free
    // space needs the expo-file-system package (asked the team before adding it). A crop's offline copy
    // is a few kilobytes, so for now offline access is always allowed.
    if (offlineSetting === 'Always save offline') return run(() => saved.save(cropId, true));
    if (offlineSetting === 'Never save offline') return run(() => saved.save(cropId, false));
    Alert.alert(t('saved.askOfflineTitle'), t('saved.askOfflineBody'), [
      { text: t('settings.cancel'), style: 'cancel' },
      { text: t('saved.notOffline'), onPress: () => run(() => saved.save(cropId, false)) },
      { text: t('saved.keepOffline'), onPress: () => run(() => saved.save(cropId, true)) },
    ]);
  }

  const label = isSaved ? t('saved.saved') : t('saved.save');
  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ selected: isSaved, disabled: busy }}
        disabled={busy}
        onPress={onPress}
        style={({ pressed }) => [styles.button, isSaved && styles.buttonSaved, (pressed || busy) && { opacity: 0.7 }]}>
        <AppText style={[styles.label, isSaved && { color: colors.onPrimary }]}>
          {isSaved ? `✓ ${label}` : label}
        </AppText>
      </Pressable>
      <AccountPromptModal
        visible={promptOpen}
        feature="save"
        returnToCropId={cropId}
        onClose={() => setPromptOpen(false)}
      />
    </>
  );
}

const styles = StyleSheet.create({
  button: {
    minHeight: 44,
    paddingHorizontal: spacing.md,
    borderRadius: radii.button,
    backgroundColor: colors.surface,
    borderWidth: 1.5,
    borderColor: colors.surface,
    justifyContent: 'center',
  },
  buttonSaved: { backgroundColor: 'transparent' },
  label: { fontWeight: '700', color: colors.primaryDark },
});
