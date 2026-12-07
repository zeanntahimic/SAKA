/**
 * The small mark for one calendar event. The shape says what kind of date it is,
 * the color says which crop (Crop Calendar legend):
 *   planting date = dot, early-harvest window = bar, harvest date = square, planting season start = ring.
 */
import { View } from 'react-native';

import type { EventType } from '@/lib/cropCalendar';

export function CalendarMarker({ eventType, color, size = 10 }: { eventType: EventType; color: string; size?: number }) {
  switch (eventType) {
    case 'planting date':
      return <View style={{ width: size, height: size, borderRadius: size / 2, backgroundColor: color }} />;
    case 'early-harvest window':
      return <View style={{ width: size * 1.4, height: size / 2.5, borderRadius: 2, backgroundColor: color }} />;
    case 'estimated harvest date':
      return <View style={{ width: size, height: size, borderRadius: 2, backgroundColor: color }} />;
    case 'planting season start':
      return <View style={{ width: size, height: size, borderRadius: size / 2, borderWidth: 2, borderColor: color }} />;
  }
}
