/**
 * "I planted this" at the bottom of crop details (wireframe wf_04): opens the planting date screen (UC4).
 * Guests see what My Crops offers plus Sign Up / Log In instead.
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useSession } from '@/state/session';

import { AccountPromptModal } from './AccountPrompt';
import { BigButton } from './BigButton';
import { colors, spacing } from './theme';

export function PlantedButton({ cropId }: { cropId: number }) {
  const { t } = useTranslation();
  const { role } = useSession();
  const insets = useSafeAreaInsets();
  const [promptOpen, setPromptOpen] = useState(false);

  // Guests see a sign-up prompt; farmers and admins (Farmer view) use it. The Master Admin has no farmer features.
  if (role === 'master_admin') return null;

  function onPress() {
    if (role === 'guest') return setPromptOpen(true);
    router.push({ pathname: '/farmer/crops/plant/[id]', params: { id: String(cropId) } });
  }

  return (
    <View
      style={{
        padding: spacing.md,
        paddingBottom: insets.bottom + spacing.md,
        backgroundColor: colors.surface,
        borderTopWidth: 1,
        borderTopColor: colors.border,
      }}>
      <BigButton label={t('myCrops.iPlantedThis')} onPress={onPress} />
      <AccountPromptModal
        visible={promptOpen}
        feature="myCrops"
        returnToCropId={cropId}
        onClose={() => setPromptOpen(false)}
      />
    </View>
  );
}
