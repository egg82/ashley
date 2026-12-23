// The person card's footer: where the rest of what she holds about the person lives today. Links only, so each setting has
// one home: the board's page, and the Household room's panels by their heading ids.
export const FOOT: readonly { label: string; href: string }[] = [
  { label: 'Reminders', href: '/board' },
  { label: 'Quiet hours', href: '/settings/household#hh-quiet-h' },
  { label: 'What she does without asking', href: '/settings/household#hh-trust-h' },
];

export function PersonFoot() {
  return (
    <nav class="person-card-foot" aria-label="More about you">
      {FOOT.map((l) => <a key={l.href} class="btn sm ghost" href={l.href}>{l.label}</a>)}
    </nav>
  );
}
