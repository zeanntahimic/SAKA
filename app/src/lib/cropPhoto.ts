/**
 * Crop photos are kept in the public Supabase Storage bucket "crop-photos"; crops.photo holds the file
 * name (e.g. "taro.jpg") and crops.photo_source the credit shown under the details.
 * expo-image keeps a copy on the phone after the first view, so a photo seen once also shows offline.
 */
import { supabase } from './supabase';

export const CROP_PHOTO_BUCKET = 'crop-photos';

export function cropPhotoUrl(photo: string | null | undefined): string | null {
  if (!photo) return null;
  return supabase.storage.from(CROP_PHOTO_BUCKET).getPublicUrl(photo).data.publicUrl;
}
