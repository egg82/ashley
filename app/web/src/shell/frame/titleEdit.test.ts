import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const built = await build({
  stdin: { contents: "export * from './titleEdit.ts';", resolveDir: fileURLToPath(new URL('.', import.meta.url)), loader: 'ts' },
  bundle: true, write: false, format: 'esm', platform: 'node', logLevel: 'silent',
});
const { titleEdit } = (await import(`data:text/javascript;base64,${Buffer.from(built.outputFiles[0]!.text).toString('base64')}`)) as typeof import('./titleEdit');

function editing(took: boolean) {
  const sent: string[] = [];
  const edit = titleEdit(async (title) => {
    sent.push(title);
    return took;
  });
  edit.start();
  return { edit, sent };
}

test('a saved title is sent trimmed and closes the box, and the blur after Enter sends nothing more', async () => {
  const { edit, sent } = editing(true);
  const enter = edit.commit('  Oak shelf ', 'Shelf');
  const blur = edit.commit('  Oak shelf ', 'Shelf');
  await Promise.all([enter, blur]);
  await edit.commit('Oak shelf', 'Shelf');
  assert.deepEqual(sent, ['Oak shelf']);
  assert.equal(edit.editing.value, false);
});

test('Esc closes the box, and the blur that follows it saves nothing', async () => {
  const { edit, sent } = editing(true);
  edit.cancel();
  await edit.commit('Oak shelf', 'Shelf');
  assert.deepEqual(sent, []);
  assert.equal(edit.editing.value, false);
});

test('a blank or unchanged title is not sent', async () => {
  for (const typed of ['', '   ', 'Shelf']) {
    const { edit, sent } = editing(true);
    await edit.commit(typed, 'Shelf');
    assert.deepEqual(sent, []);
    assert.equal(edit.editing.value, false);
  }
});

test('a failed save says so and keeps the box open; the next edit starts clean', async () => {
  const { edit, sent } = editing(false);
  await edit.commit('Oak shelf', 'Shelf');
  assert.equal(edit.editing.value, true);
  assert.equal(edit.failed.value, true);
  await edit.commit('Oak shelf', 'Shelf');
  assert.deepEqual(sent, ['Oak shelf', 'Oak shelf']);
  edit.cancel();
  edit.start();
  assert.equal(edit.failed.value, false);
});
