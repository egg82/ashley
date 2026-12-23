/** Set when a person picks an area, so the room that opens on a phone shows the area and not the list. */
export let chosen = false;

export function pickArea(): void {
  chosen = true;
}

export function forgetPick(): void {
  chosen = false;
}
