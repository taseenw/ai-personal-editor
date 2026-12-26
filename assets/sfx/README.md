gunshot.wav: "Game gun shot" (Mixkit sfx 1662, https://mixkit.co/free-sound-effects/gun/), Mixkit Sound Effects
Free License: free to use in videos; not for redistribution as a sound file, so it is gitignored.
Fetch again: curl -L -o /tmp/g.mp3 https://assets.mixkit.co/active_storage/sfx/1662/1662-preview.mp3 then
ffmpeg -i /tmp/g.mp3 -af "silenceremove=start_periods=1:start_threshold=-45dB" -ar 48000 -ac 2 gunshot.wav
If missing, food.py falls back to the synthesized one (sfx.py). If Taseen gives his own file, put it here.
