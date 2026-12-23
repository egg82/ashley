// The tray beside the message box (`tray.ts`): a chip for each file waiting to be sent, its thumbnail or its name, why
// it was not kept when it was not, and a button to remove it. `going` holds the buttons while the files are being sent.
import { takenOut, trayOn, undrawn } from './tray';

export function TrayChips({ thread, going }: { thread: string; going: boolean }) {
  const held = trayOn(thread);
  if (!held.length) return null;
  return (
    <ul class="tray" aria-label="Files to send">
      {held.map(({ key, file, url, why }) => (
        <li key={key} class={why === null ? 'paste-chip tray-chip' : 'paste-chip tray-chip refused'}>
          {url ? <img class="tray-thumb" src={url} alt={file.name} title={file.name} onError={() => undrawn(thread, file)} /> : <span class="paste-chip-name" title={file.name}>{file.name}</span>}
          {why !== null && <span class="tray-why" role="alert">{url ? `${file.name}: ${why}` : why}</span>}
          <button class="paste-chip-x" type="button" disabled={going} aria-label={`Remove ${file.name}`} onClick={() => takenOut(thread, file)}>{'\u00d7'}</button>
        </li>
      ))}
    </ul>
  );
}
