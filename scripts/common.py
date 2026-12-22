"""Shared helpers for the edit-video skill scripts."""
import json
import re
import os
import shutil
import subprocess

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = shutil.which('ffmpeg') or '/opt/homebrew/bin/ffmpeg'
FP = shutil.which('ffprobe') or '/opt/homebrew/bin/ffprobe'
VIDEO_EXT = ('.mp4', '.mov', '.m4v')
W, H = 1080, 1920


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)


def out(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def err(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def save(path, data):
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, indent=1, ensure_ascii=False)


def config():
    return load(os.path.join(SKILL, 'config.json'), {})


def probe(f):
    """(width, height, fps, duration) as displayed: phone clips are stored sideways with a rotation flag that
    ffmpeg applies on decode, so a +-90 rotation swaps width and height."""
    j = json.loads(out([FP, '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate:stream_side_data=rotation',
                        '-show_entries', 'format=duration', '-of', 'json', f]))
    s = j['streams'][0]
    w, h = s['width'], s['height']
    rot = next((int(d['rotation']) for d in s.get('side_data_list', []) if 'rotation' in d), 0)
    if abs(rot) % 180 == 90:
        w, h = h, w
    return w, h, s['r_frame_rate'], float(j['format']['duration'])


def audio_offset(media):
    """Seconds the audio track starts after the video (phone clips: ~0.2-0.3 s). Audio pulled out with ffmpeg starts
    at 0, but cuts are made on the video timeline, so every audio-derived time must be shifted by this. Ignoring it
    put every cut ~0.25 s early: silence at the start of each line and the ends of words clipped (fixed 2026-12-18)."""
    j = json.loads(out([FP, '-v', 'error', '-show_entries', 'stream=codec_type,start_time', '-of', 'json', media]))
    st = {s['codec_type']: float(s.get('start_time', 0) or 0) for s in j.get('streams', [])}
    return round(st.get('audio', 0.0) - st.get('video', 0.0), 4) if 'audio' in st and 'video' in st else 0.0


def silences(f, db=-38, d=0.35):
    """[(start, end), ...] of silence in f's audio."""
    log = err([FF, '-hide_banner', '-i', f, '-af', f'silencedetect=n={db}dB:d={d}', '-f', 'null', '-'])
    res, start = [], None
    for line in log.splitlines():
        if 'silence_start' in line:
            start = float(line.split('silence_start:')[1].split()[0])
        elif 'silence_end' in line and start is not None:
            res.append((max(start, 0.0), float(line.split('silence_end:')[1].split()[0])))
            start = None
    if start is not None:
        res.append((start, float('inf')))
    return res


def whisper(model):
    from faster_whisper import WhisperModel
    return WhisperModel(model, device='cpu', compute_type='int8')


VERBATIM = "Umm, so, like, I- I was, uh, I was thinking, like, it's- it's a, you know, it's a thing."
_ALIGN = None


def align_words(segs, wav):
    """Tight word edges: WhisperX forced alignment (wav2vec2) on the Whisper segments' text.
    Whisper's own word times drift 0.1-0.3s; aligned ones sit on the actual sound."""
    global _ALIGN
    import whisperx
    if _ALIGN is None:
        _ALIGN = whisperx.load_align_model(language_code='en', device='cpu')
    audio = whisperx.load_audio(wav)
    res = whisperx.align([{'start': s.start, 'end': s.end, 'text': s.text} for s in segs], *_ALIGN, audio, 'cpu',
                         return_char_alignments=False)
    words = [{'text': w['word'].strip(), 'start': w.get('start'), 'end': w.get('end')}
             for seg in res['segments'] for w in seg.get('words', [])]
    for k, w in enumerate(words):   # numbers/symbols can come back unaligned: borrow the neighbours' edges
        if w['start'] is None:
            prev = next((words[j]['end'] for j in range(k - 1, -1, -1) if words[j]['end'] is not None), 0.0)
            nxt = next((words[j]['start'] for j in range(k + 1, len(words)) if words[j]['start'] is not None), prev + 0.3)
            w['start'], w['end'] = prev, nxt
    return [{**w, 'start': round(w['start'], 3), 'end': round(w['end'], 3)} for w in words]


def transcribe(model, media, wav, prompt=None, align=True):
    """Word list [{'text','start','end'}] and segment list for media. align=True snaps word edges with WhisperX."""
    run([FF, '-loglevel', 'error', '-y', '-i', media, '-vn', '-ac', '1', '-ar', '16000', wav])
    # Verbatim mode: Whisper normally "cleans up" restarts ("it was a- it was a Python library" -> once), which hides
    # the repeats we need to cut. No conditioning on previous text + a disfluent prompt keeps them in.
    segs, _ = model.transcribe(wav, word_timestamps=True, vad_filter=False, condition_on_previous_text=False,
                               initial_prompt=VERBATIM + (' ' + prompt if prompt else ''))
    segs = list(segs)
    off = audio_offset(media)
    sh = lambda ws: [{**w, 'start': round(w['start'] + off, 3), 'end': round(w['end'] + off, 3)} for w in ws]
    if align:
        try:
            return sh(align_words(segs, wav)), [(s.start + off, s.end + off, s.text.strip()) for s in segs]
        except Exception as e:  # never block an edit on the aligner
            print(f'WARNING: WhisperX alignment failed ({e}); using Whisper word times')
    words, lines = [], []
    for s in segs:
        lines.append((s.start, s.end, s.text.strip()))
        for w in s.words:
            t = w.word.strip()
            # Whisper splits numbers/model names into pieces: "8" "-4" "-5" / "GPT" "-5"; glue them back
            if words and t[:1] in '-.' and t[1:2].isdigit() and words[-1]['text'][-1:].isalnum():
                words[-1]['text'] += t
                words[-1]['end'] = round(w.end, 3)
                continue
            words.append({'text': w.word.strip(), 'start': round(w.start, 3), 'end': round(w.end, 3)})
    return sh(words), [(a + off, b + off, t) for a, b, t in lines]


def norm(t):
    return re.sub(r"[^\w']", '', t).lower()


def find_restarts(words, max_back=8, min_len=2):
    """Index ranges [(i, j), ...] of abandoned attempts: words[i:j] is said, then said again from j
    ("it was a Python- it was a Python library"). Keeping words[j:] and dropping words[i:j] removes the restart.
    Also catches a single repeated word ("I- I", "the the")."""
    out, k = [], 0
    n = len(words)
    while k < n:
        hit = None
        for back in range(1, max_back + 1):          # does the phrase starting at k restart `back` words later?
            j = k + back
            if j >= n:
                break
            need = min_len if back > 1 else 1
            same = 0
            while j + same < n and k + same < j and norm(words[k + same]['text']) == norm(words[j + same]['text']):
                same += 1
            # a restart breaks off mid-phrase ("it was a Python-", "the tiny bit of"). A finished phrase followed by
            # the same words is deliberate repetition ("there's gonna be gaps. Gaps where you...", "on top of
            # that, that adds"): never cut it (2026-12-22, it ate "Gaps where you can doom scroll").
            prev = words[j - 1]['text']
            stutter = prev.endswith('-') or (words[j]['start'] - words[j - 1]['end'] > 0.2
                                              and prev[-1:] not in ',.?!;:')
            whole = same == back and prev[-1:] not in ',.?!;:'      # exact repeat with no clause break ("the the")
            if same >= need and (stutter or whole) and norm(words[k]['text']):
                hit = (k, j)
        if hit:
            out.append(hit)
            k = hit[1]
        else:
            k += 1
    return out


class Voice:
    """Loudness envelope of a clip (10 ms steps), with a threshold set from THIS clip: its own background noise and
    its own speech level. Used to put cut points right where the voice starts and stops, so no quiet time is kept
    and nothing is hard-coded to one recording."""

    def __init__(self, media, words, wav):
        import numpy as np
        run([FF, '-loglevel', 'error', '-y', '-i', media, '-vn', '-ac', '1', '-ar', '16000', wav])
        import wave
        with wave.open(wav) as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        off = audio_offset(media)          # put the envelope on the video timeline (audio may start late)
        if off > 0:
            a = np.concatenate([np.zeros(int(off * 16000), np.float32), a])
        hop = 160
        n = len(a) // hop
        rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-10)
        self.db = 20 * np.log10(rms)
        self.db = np.convolve(self.db, np.ones(3) / 3, mode='same')       # 30 ms smoothing
        inside = np.zeros(n, bool)
        for x in words:
            inside[int(x['start'] * 100):int(x['end'] * 100) + 1] = True
        speech = np.percentile(self.db[inside], 90) if inside.any() else self.db.max()
        noise = np.percentile(self.db[~inside], 20) if (~inside).any() else self.db.min()
        self.noise, self.speech = float(noise), float(speech)
        # breaths/room tone sit well under the voice: cut at the louder of 45% of the way up from the noise floor,
        # or 28 dB under this speaker's speech level
        self.thr = max(noise + 0.45 * (speech - noise), speech - 28)
        # word endings fade (t, k, s, breathy vowels): follow them further down before calling it silence
        # ...but never more than 30 dB under his speech: in a very quiet room (noise -87 dB) a looser floor lets
        # breaths (-56..-62 dB) count as the word's fade and leaves ~0.3 s of air at joins (2026-12-22)
        self.thr_off = max(noise + 0.28 * (speech - noise), speech - 30)

    def onset(self, t, back=0.35, fwd=0.45, floor=0.0):
        """Where the voice really starts around word start t (never before `floor`, the previous word's end)."""
        lo, hi = max(0, int((max(t - back, floor)) * 100)), min(len(self.db), int((t + fwd) * 100))
        # first frame that starts 30 ms of continuous voice (a click or mic bump is shorter)
        for i in range(lo, hi):
            if all(self.db[j] > self.thr for j in range(i, min(i + 3, len(self.db)))):
                return i / 100
        return t

    def loud(self, t):
        i = min(len(self.db) - 1, max(0, int(t * 100)))
        return self.db[i] > self.thr

    def valley(self, a, b, late=True):
        """Where to cut between a and b when two sounds run together: the quiet dip. late=True takes the LAST
        frame within 4 dB of the dip's floor, so a soft word ending (the "r" in "OpenWhispr") is kept whole
        (2026-12-18: cutting at the absolute minimum clipped it)."""
        lo, hi = max(0, int(a * 100)), min(len(self.db), int(b * 100) + 1)
        if hi <= lo:
            return a
        import numpy as np
        seg = self.db[lo:hi]
        i = int(np.argmin(seg))
        if late:
            floor = seg[i]
            j = i
            while j + 1 < len(seg) and seg[j + 1] <= floor + 4:
                j += 1
            i = j
        return (lo + i) / 100

    def offset(self, t, fwd=0.45, back=0.45, ceil=1e9):
        """Where the voice really stops around word end t (never past `ceil`, the next word's start)."""
        lo, hi = max(0, int((t - back) * 100)), min(len(self.db), int((min(t + fwd, ceil)) * 100))
        loud = [i for i in range(lo, hi) if self.db[i] > self.thr]
        # last loud frame that is connected to the word (stop at the first 120 ms quiet run after t)
        end, quiet = None, 0
        for i in range(lo, hi):
            if self.db[i] > self.thr_off:
                if quiet >= 12 and i / 100 > t:     # a new sound after a real gap past the word: not this word
                    break
                end, quiet = i, 0
            else:
                quiet += 1
                if i / 100 > t and quiet >= 12:
                    break
        return (end + 1) / 100 if end is not None else t
