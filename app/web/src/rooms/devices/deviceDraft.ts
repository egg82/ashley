// What the add form asks for, and the request it becomes.
import type { AddDeviceRequest } from '../../api/types';

export type Draft = { name: string; place: string; audience: 'household' | 'present'; medium: 'spoken' | 'text'; controls: boolean; forgotten: boolean };

export const blank = (place: string): Draft => ({ name: '', place, audience: 'household', medium: 'text', controls: false, forgotten: false });

export const ready = (d: Draft): boolean => d.name.trim() !== '' && d.place.trim() !== '';

/** A spoken device opens commands, a text screen opens chat: the form never asks for a conversation kind. */
export function requestOf(d: Draft): AddDeviceRequest {
  return {
    name: d.name.trim(),
    place: d.place.trim(),
    audience: d.audience,
    medium: d.medium,
    kind: d.medium === 'spoken' ? 'command' : 'chat',
    takes_controls: d.medium === 'text' && d.controls,
    remembered: !d.forgotten,
  };
}
