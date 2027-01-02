# SPDX-License-Identifier: GPL-2.0-or-later
"Playback assertions for a dedicated, disposable xemu guest."
import json
from time import monotonic, sleep


class Trial:
    def __init__(self, rpc, media, journal):
        self.rpc = rpc
        self.media = media
        self.journal = journal

    def sample(self, phase):
        now = self.media('now_playing')
        dash = self.rpc('Xbox.GetDashboardStatus')
        row = dict(phase=phase, state=now.get('state'), pos=now.get('elapsed_seconds', 0),
                   duration=now.get('duration_seconds', 0), window=dash['window_name'],
                   free=dash['memory']['available_bytes'], total=dash['memory']['total_bytes'],
                   uptime=dash['kodi_uptime_seconds'])
        if now.get('title') in ('Signal 1', 'Signal 2'):
            row['signal'] = now['title']
        print(json.dumps(row), file=self.journal, flush=True)
        return row

    def until(self, phase, test, seconds=30):
        end = monotonic() + seconds
        while monotonic() < end:
            row = self.sample(phase)
            if test(row):
                return row
            sleep(.75)
        raise TimeoutError(phase)

    def home(self, phase):
        return self.until(phase, lambda r: r['state'] == 'idle' and r['window'] == 'home')

    def stop(self, phase, player):
        self.rpc('Player.Stop', dict(playerid=player))
        return self.home(phase + '.stop')

    def movie(self, phase, movie_id):
        self.home(phase + '.before')
        self.media('play_movie', movie_id=movie_id)
        start = self.until(phase + '.open', lambda r: r['state'] == 'playing' and r['pos'] > 0)
        self.until(phase + '.advance', lambda r: r['state'] == 'playing'
                   and r['pos'] > start['pos'] + .5)
        sleep(8)
        end = self.sample(phase + '.continued')
        if end['state'] != 'playing' or end['pos'] <= start['pos'] + 1:
            raise RuntimeError(phase + ' stopped advancing')
        self.stop(phase, 1)

    def album(self, phase, album_id, controls=False):
        self.home(phase + '.before')
        self.media('play_album', album_id=album_id)

        def track(number, step, floor=1, timeout=50):
            return self.until(phase + '.' + step,
                              lambda r: r.get('signal') == f'Signal {number}'
                              and r['state'] == 'playing' and r['pos'] >= floor, timeout)

        track(1, 'first')
        if controls:
            self.rpc('Player.Seek', dict(playerid=0, value={'percentage': 50}))
            seek = track(1, 'seek', 8, timeout=4)
            if seek['pos'] > 12:
                raise RuntimeError('seek overshot')
            track(1, 'seek_progress', seek['pos'] + .5)
            self.rpc('Player.GoTo', dict(playerid=0, to='next'))
            track(2, 'next', timeout=8)
            self.rpc('Player.GoTo', dict(playerid=0, to='previous'))
            track(1, 'previous', timeout=8)
        second = track(2, 'second')
        track(2, 'second_progress', second['pos'] + 1)
        if controls:
            track(2, 'near_end', 15)
            self.home(phase + '.eof')
        else:
            self.stop(phase, 0)
