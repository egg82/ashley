// What drives the face. The face reads nothing else: no page state, no audio, no text.
import type { FaceViseme, Gesture, Mood, RestPose } from './faceData.ts';

export interface FaceInput {
  /** Shown or not; it grows in and shrinks out (a fade under reduced motion). */
  visible: boolean;
  /** Her state, which picks the rest pose when no mood is given. `unreachable` shows the grey mark, never a face. */
  pose: RestPose | 'unreachable';
  /** The mouth shape sounding now while her voice plays here; `null` when it is not playing. */
  viseme: FaceViseme | null;
  /** The mood of what she is saying now; `null` holds the rest pose of `pose`. */
  mood: Mood | null;
  /** A gesture plays once each time `seq` changes. */
  gesture: { kind: Gesture; seq: number } | null;
  /** Where she looks, -1..1 across and up the screen from straight ahead (0, 0: at the viewer). */
  gaze: { x: number; y: number };
  /** Reduced motion: no gestures, no sway or tweens of the head, no decorative effects. The mouth still moves. */
  reduced: boolean;
}

export const FACE_AT_REST: FaceInput = {
  visible: false, pose: 'idle', viseme: null, mood: null, gesture: null, gaze: { x: 0, y: 0 }, reduced: false,
};
