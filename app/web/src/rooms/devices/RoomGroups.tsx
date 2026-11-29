// The devices by room: a mono room label over a plain card per device, then a dashed tile to add one.
import type { Room } from './plan';
import { DeviceTile } from './DeviceTile';
import { adding } from './devices';

export function RoomGroups({ rooms }: { rooms: Room[] }) {
  return (
    <div class="rg">
      {rooms.map((r) => (
        <section key={r.key} aria-label={r.name}>
          <span class="label rg-name">{r.name}</span>
          <div class="rg-tiles">{r.devices.map((d) => <DeviceTile key={d.id} d={d} />)}</div>
        </section>
      ))}
      <section aria-label="New">
        <span class="label rg-name">New</span>
        <div class="rg-tiles"><button class="dt add" type="button" onClick={() => (adding.value = 'form')}>+ Add a device</button></div>
      </section>
    </div>
  );
}
