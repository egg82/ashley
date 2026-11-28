// Arming a voice speaker to learn the signed-in person's voice, apart from `client.ts`, which is at its size limit.
import { answer } from './client';
import type { paths } from './schema';

type Enrolment = paths['/api/memory/voice/enrolments']['post']['responses'][201]['content']['application/json'];

/** Arms a voice speaker to learn the signed-in person's voice from its next wakes; it lapses on its own. */
export async function armEnrolment(deviceId: number): Promise<Enrolment> {
  const response = await fetch('/api/memory/voice/enrolments', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ device_id: deviceId }),
  });
  return answer(response, 201, 'POST /api/memory/voice/enrolments');
}
