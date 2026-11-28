// The signed-in person's enrolment flow, bound to the API and to the voiceprints the Your voice tab keeps.
import { getDevices, getVoiceprints } from '../api/client';
import { armEnrolment } from '../api/enrolment';
import { enrolFlow } from '../components/parts/enrolFlow';
import { prints } from '../rooms/memory/voice';

export const enrol = enrolFlow({
  devices: async () => (await getDevices()).devices,
  arm: armEnrolment,
  prints: async () => (await getVoiceprints()).prints,
  held: () => prints.value.length,
  keep: (read) => void (prints.value = [...read]),
});
