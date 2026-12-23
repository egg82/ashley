// The kiosk's data sources for the shared parts, backed by its signals and its cookie routes.
// `KIOSK_SOURCES` is every one of them, for whatever draws a part here; the conversation's drawer adds its own.
import { computed, signal } from '@preact/signals';
import type { PartSources } from '../components/parts/registry';
import type { AgendaSource, AttentionSource, ControlsSource, DoneSource, HomeSource, ListSource, PrinterSource, WeatherSource } from '../components/parts/sources';
import { controls, controlStates, glance, lately, press } from './state';

export const kioskControls: ControlsSource = { controls, states: controlStates, press };
export const kioskHome: HomeSource = { home: computed(() => glance.value?.home) };
export const kioskAgenda: AgendaSource = {
  agenda: computed(() => {
    const seen = glance.value;
    return seen && { connected: !seen.not_connected.includes('calendar'), events: seen.calendar };
  }),
};
export const kioskWeather: WeatherSource = {
  weather: computed(() => {
    const seen = glance.value;
    return seen && { connected: seen.weather_connected, reading: seen.weather };
  }),
};
export const kioskList: ListSource = {
  list: computed(() => {
    const seen = glance.value;
    return seen && { state: seen.shared_list_state, list: seen.shared_list };
  }),
};
export const kioskDone: DoneSource = { done: lately };
/** What needs a person is theirs, and the device's routes read none of it, so a kiosk shows it as unknown. */
export const kioskAttention: AttentionSource = { attention: signal(null) };
/** The device's routes read no printers, so a kiosk shows a printer as unknown. */
export const kioskPrinter: PrinterSource = { printers: signal(null), watch: () => () => undefined };

export const KIOSK_SOURCES: PartSources = {
  controls: kioskControls, home: kioskHome, attention: kioskAttention, printer: kioskPrinter, agenda: kioskAgenda, weather: kioskWeather, board: kioskDone, todo: kioskList,
  unread: ['attention', 'printer'], conversation: () => null,
};
