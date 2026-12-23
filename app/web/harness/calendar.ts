// The calendar cases the harnesses answer a glance with, by `?cal=`: `full` a late event, an all-day one and a long title,
// `tomorrow` nothing left today, `clear` nothing on, `under_way` events that began earlier, `unread` a calendar that could not be read, `none` not connected.
import type { KioskEvent } from '../src/api/types';

const TOMORROW: KioskEvent[] = [{ title: 'Dentist', day: 'tomorrow', time: '15:30', until_time: null }];

export const CALENDARS: Record<string, { connected: boolean; events: KioskEvent[] | null }> = {
  full: { connected: true, events: [
    { title: 'Bins out', day: 'today', time: null, until_time: null },
    { title: 'Climbing, then picking up the parcel from the shop on the corner before it shuts for the holidays', day: 'today', time: '18:30', until_time: null },
    { title: 'Supercalifragilisticexpialidocious-rehearsal-room-booking-reference-4471', day: 'today', time: '20:00', until_time: null },
    { title: 'Take the washing in', day: 'today', time: '23:59', until_time: null },
    ...TOMORROW,
  ] },
  tomorrow: { connected: true, events: TOMORROW },
  clear: { connected: true, events: [] },
  under_way: { connected: true, events: [
    { title: 'Bins out', day: 'today', time: null, until_time: null },
    { title: 'Night shift', day: 'today', time: null, until_time: '01:00' },
    { title: 'Conference', day: 'today', time: null, until_time: '14:00' },
    { title: 'Climbing', day: 'today', time: '18:30', until_time: null },
  ] },
  unread: { connected: true, events: null },
  none: { connected: false, events: null },
};
