/**
 * Shown when a guest taps something that needs an account (CLAUDE.md section 4): what the feature
 * offers, then "Sign Up" or "Log In". As a pop-up (AccountPromptModal) or inside a screen (AccountPromptPanel).
 */
import { router } from 'expo-router';
import { useTranslation } from 'react-i18next';
import { Modal, Pressable, StyleSheet } from 'react-native';

import { rememberCropForAfterLogin } from '@/lib/returnAfterLogin';

import { AppText } from './AppText';
import { BigButton } from './BigButton';
import { Card } from './Card';
import { spacing } from './theme';

/** Which feature the guest tried. Each has its own title and explanation in the translation files. */
export type AccountFeature = 'save' | 'savedCrops' | 'myCrops' | 'checkPlanting' | 'aiPlanner';

type Props = {
  feature: AccountFeature;
  /** The crop to open again after the guest logs in or signs up. */
  returnToCropId?: number;
  onClose?: () => void;
};

function PromptContent({ feature, returnToCropId, onClose }: Props) {
  const { t } = useTranslation();

  function goTo(mode: 'signup' | 'login') {
    if (returnToCropId !== undefined) rememberCropForAfterLogin(returnToCropId);
    onClose?.();
    router.push({ pathname: '/guest/login', params: { mode } });
  }

  return (
    <Card>
      <AppText variant="heading" accessibilityRole="header">
        {t(`accountOnly.${feature}.title`)}
      </AppText>
      <AppText>{t(`accountOnly.${feature}.body`)}</AppText>
      <BigButton label={t('welcome.signUp')} onPress={() => goTo('signup')} />
      <BigButton variant="secondary" label={t('welcome.logIn')} onPress={() => goTo('login')} />
      {onClose ? <BigButton variant="link" label={t('accountOnly.notNow')} onPress={onClose} /> : null}
    </Card>
  );
}

export function AccountPromptPanel(props: Props) {
  return <PromptContent {...props} />;
}

export function AccountPromptModal({ visible, ...props }: Props & { visible: boolean; onClose: () => void }) {
  const { t } = useTranslation();
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={props.onClose}>
      {/* Tapping the dark area closes the pop-up, like "Not now". */}
      <Pressable accessibilityLabel={t('accountOnly.notNow')} style={styles.backdrop} onPress={props.onClose}>
        <Pressable accessible={false} onPress={() => {}} style={styles.sheet}>
          <PromptContent {...props} />
        </Pressable>
      </Pressable>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, backgroundColor: 'rgba(22, 48, 30, 0.45)', justifyContent: 'center', padding: spacing.md },
  sheet: { width: '100%' },
});

