// The calendar cases the harnesses answer a glance with, by `?cal=`: `full` a late event, an all-day one and a long title,
// `tomorrow` nothing left today, `clear` nothing on, `unread` a calendar that could not be read, `none` not connected.
import type { KioskEvent } from '../src/api/types';

const TOMORROW: KioskEvent[] = [{ title: 'Dentist', day: 'tomorrow', time: '15:30' }];

export const CALENDARS: Record<string, { connected: boolean; events: KioskEvent[] | null }> = {
  full: { connected: true, events: [
    { title: 'Bins out', day: 'today', time: null },
    { title: 'Climbing, then picking up the parcel from the shop on the corner before it shuts for the holidays', day: 'today', time: '18:30' },
    { title: 'Supercalifragilisticexpialidocious-rehearsal-room-booking-reference-4471', day: 'today', time: '20:00' },
    { title: 'Take the washing in', day: 'today', time: '23:59' },
    ...TOMORROW,
  ] },
  tomorrow: { connected: true, events: TOMORROW },
  clear: { connected: true, events: [] },
  unread: { connected: true, events: null },
  none: { connected: false, events: null },
};
