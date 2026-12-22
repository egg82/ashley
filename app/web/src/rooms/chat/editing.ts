import { signal } from '@preact/signals';

/** The piece being edited as a new version, if one is. */
export const editing = signal<number | null>(null);
