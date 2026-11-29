// The household's time zone as a 24-hour dial.
import { Dial } from './Dial';
import { draft } from './state';

export function TimeDial() {
  const d = draft.value;
  if (!d) return null;
  return <Dial timezone={d.timezone} writing={{ locale: d.locale, clock: d.clock }} />;
}
