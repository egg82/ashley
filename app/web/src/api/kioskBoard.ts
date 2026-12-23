// What she did lately that anyone in the household may read, as the kiosk's cookie reads it.
import { answer } from './client';
import type { KioskBoard } from './types';

export async function getKioskBoard(): Promise<KioskBoard> {
  return answer(await fetch('/api/kiosk/board'), 200, 'GET /api/kiosk/board');
}
