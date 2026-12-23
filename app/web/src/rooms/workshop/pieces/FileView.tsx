// An image or file piece (a text file or PDF opened in place, `FilePreview.tsx`): the bytes are kept by the server and reached through a short-lived link (`piece.file.url`,
// read again before it ends, `model/bench.ts`). An image shows edge to edge and opens full size in a tab; any file, an
// image too, is saved from its link under its own name.
import type { BenchPiece } from '../../../api/types';
import { bytesText, typeText } from '../model/size';
import { FilePreview } from './FilePreview';
import { Picture, PointedFoot } from './PictureView';
import { Foot, Status } from './Status';
import { shownAs } from './textFile';

type Kept = NonNullable<BenchPiece['file']>;

/** A kept file's name, size and type, with its Download. */
export function FileFoot({ file }: { file: Kept }) {
  return (
    <Foot say={<><b class="pfile-name">{file.name}</b><span class="meta">{bytesText(file.size_bytes)} · {typeText(file.media_type)}</span></>}>
      {file.url && <a class="btn sm" href={file.url} download={file.name}>Download</a>}
    </Foot>
  );
}

/** A kept file whose bytes no link reaches now. */
export function FileAway({ file }: { file: Kept }) {
  return <div class="pbody pstack"><Status tone="wait" word="Can't be reached right now" /><FileFoot file={file} /></div>;
}

export function FileView({ piece, closed }: { piece: BenchPiece; closed: boolean }) {
  const file = piece.file;
  if (!file) return <div class="pbody"><span class="unk">not a file this page can show</span></div>;
  if (!file.url) return <FileAway file={file} />;
  if (!file.image) {
    const shown = shownAs(file.media_type, file.name);
    return (
      <div class="pfile">
        {shown && <FilePreview key={`${piece.id}:${piece.piece_version}`} shown={shown} file={file} url={file.url} />}
        <div class="pbody"><FileFoot file={file} /></div>
      </div>
    );
  }
  return (
    <div class="pbody bleed">
      <Picture url={file.url} name={file.name} region={piece.region_pointer} />
      <div class="ppad">
        {piece.region_pointer && <PointedFoot piece={piece} closed={closed} />}
        <FileFoot file={file} />
      </div>
    </div>
  );
}
