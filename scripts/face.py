"""Where the speaker's face is in a video, so captions/graphics can stay off it.

face_zone(video) -> {'top': px, 'chin': px, 'frames': n}: across the whole video, the highest forehead and the
lowest chin seen (robust percentiles), from YuNet face boxes sampled every 0.5 s.
"""
import os

MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models', 'face_yunet.onnx')


def face_zone(video, step=0.5):
    import cv2
    import numpy as np
    cv2.setLogLevel(0) if hasattr(cv2, 'setLogLevel') else None
    cap = cv2.VideoCapture(video)
    det = cv2.FaceDetectorYN.create(MODEL, '', (320, 320), 0.7)
    dur = cap.get(cv2.CAP_PROP_FRAME_COUNT) / (cap.get(cv2.CAP_PROP_FPS) or 30)
    tops, chins, t = [], [], 0.0
    while t < dur:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        t += step
        if not ok:
            continue
        h, w = fr.shape[:2]
        s = 480 / w
        sm = cv2.resize(fr, (480, round(h * s)))
        det.setInputSize((sm.shape[1], sm.shape[0]))
        _, faces = det.detect(sm)
        if faces is None:
            continue
        f = faces[0] / s                            # most confident face: box + 5 landmarks
        x, y, fw, fh = f[:4]
        eye_y = (f[5] + f[7]) / 2                   # right/left eye
        mouth_y = (f[11] + f[13]) / 2               # mouth corners
        tops.append(y - 0.12 * fh)                  # forehead above the box
        # YuNet's box runs well past the chin; mouth-to-chin is ~0.8x eye-to-mouth on a face seen head-on
        chins.append(min(y + fh, mouth_y + 0.85 * (mouth_y - eye_y)))
    if not tops:
        return None
    return {'top': float(np.percentile(tops, 5)), 'chin': float(np.percentile(chins, 95)), 'frames': len(tops)}


def face_point(video, t):
    """(cx, cy) as frame fractions: the point between the eyes at time t, or None. Punch-ins centred here make the
    face bigger without moving it, so the space around it (for captions) stays where it was."""
    import cv2
    cap = cv2.VideoCapture(video)
    det = cv2.FaceDetectorYN.create(MODEL, '', (320, 320), 0.7)
    pts = []
    for dt in (-0.3, 0.0, 0.3):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t + dt) * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        h, w = fr.shape[:2]
        s = 480 / w
        sm = cv2.resize(fr, (480, round(h * s)))
        det.setInputSize((sm.shape[1], sm.shape[0]))
        _, faces = det.detect(sm)
        if faces is not None:
            f = faces[0] / s
            pts.append(((f[4] + f[6]) / 2 / w, (f[5] + f[7]) / 2 / h))
    if not pts:
        return None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def face_at(video, t):
    """Face measurements (px) around time t: top (forehead), brow (just above the eyes), chin. None if no face."""
    import cv2
    cap = cv2.VideoCapture(video)
    det = cv2.FaceDetectorYN.create(MODEL, '', (320, 320), 0.7)
    got = []
    for dt in (-0.4, 0.0, 0.4):
        cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t + dt) * 1000)
        ok, fr = cap.read()
        if not ok:
            continue
        h, w = fr.shape[:2]
        s = 480 / w
        sm = cv2.resize(fr, (480, round(h * s)))
        det.setInputSize((sm.shape[1], sm.shape[0]))
        _, faces = det.detect(sm)
        if faces is not None:
            f = faces[0] / s
            eye, mouth = (f[5] + f[7]) / 2, (f[11] + f[13]) / 2
            got.append((f[1] - 0.12 * f[3], eye - 0.45 * (mouth - eye), min(f[1] + f[3], mouth + 0.85 * (mouth - eye))))
    if not got:
        return None
    return {'top': min(g[0] for g in got), 'brow': min(g[1] for g in got), 'chin': max(g[2] for g in got)}
