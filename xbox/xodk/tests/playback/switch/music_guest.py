# SPDX-License-Identifier: GPL-2.0-or-later
"Exercise the two generated albums via a disposable xemu guest's loopback forward."
import argparse
import base64
from http.client import HTTPConnection
from io import BytesIO
import json
import os
from pathlib import Path
import re
from time import sleep

from trial import Trial


class Guest:
    def __init__(self, port, user, password):
        self.port = port
        self.auth = 'Basic ' + base64.b64encode(f'{user}:{password}'.encode()).decode()

    def request(self, path, body=None):
        connection = HTTPConnection('127.0.0.1', self.port, timeout=12)
        try:
            connection.request('GET' if body is None else 'POST', path, body=body, headers={
                'Host': '10.0.2.15:8080', 'Authorization': self.auth, 'Content-Type': 'application/json'})
            response = connection.getresponse()
            if response.status != 200:
                raise RuntimeError(f'{path} HTTP {response.status}')
            data = response.read(2**20 + 1)
            if len(data) > 2**20:
                raise ValueError('Unexpected response size')
            return data
        finally:
            connection.close()

    def call(self, method, params=None):
        request = json.dumps(dict(id=1, jsonrpc='2.0', method=method, params=params or {}))
        response = json.loads(self.request('/mcp' if method == 'tools/call' else '/jsonrpc', request))
        if 'error' in response:
            raise RuntimeError(f'{method} error {response["error"]["code"]}')
        return response['result']

    def media(self, action, **kwargs):
        result = self.call('tools/call', dict(name='media', arguments=dict(action=action, **kwargs)))
        if result.get('isError'):
            raise RuntimeError(action)
        return result['structuredContent']


def inspect_albums(guest, cover):
    from PIL import Image, ImageChops, ImageStat

    def pixels(data):
        with Image.open(data) as image:
            if image.size != (256, 256):
                raise ValueError(f'unexpected cover size {image.size}')
            return image.convert('RGB')

    expected = pixels(cover)
    records = {}
    for ext in ('FLAC', 'MP3'):
        title = 'Switch ' + ext
        albums = guest.media('search_albums', query=title)['albums']
        album, = [a for a in albums if a['title'] == title and a['artist'] == 'Omega QA']
        tracks = guest.media('album_details', album_id=album['album_id'])
        if tracks['total'] != 2 or [t['label'] for t in tracks['items']] != ['Signal 1', 'Signal 2']:
            raise ValueError(f'{ext} track order')
        token, = {item['art'] for item in tracks['items']}
        if not re.fullmatch(r'game-[0-9]+', token):
            raise ValueError(f'{ext} missing cover token')
        image = pixels(BytesIO(guest.request('/image/' + token)))
        error = max(ImageStat.Stat(ImageChops.difference(expected, image)).mean)
        if error > 8:
            raise ValueError(f'{ext} cover mean absolute error {error:.2f}')
        records[ext] = dict(album_id=album['album_id'], cover_error=round(error, 3))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port', type=int, help='verified xemu host forward to guest 8080')
    parser.add_argument('cover', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--user', default='qa')
    parser.add_argument('--play', action='store_true', help='also exercise the FLAC controls')
    args = parser.parse_args()
    guest = Guest(args.port, args.user, os.environ['XEMU_TEST_PASSWORD'])
    args.out.mkdir(parents=True, exist_ok=False)
    albums = inspect_albums(guest, args.cover)
    (args.out / 'covers.json').write_text(json.dumps(albums, indent=2) + '\n')
    if args.play:
        with (args.out / 'events.jsonl').open('x') as stream:
            trial = Trial(guest.call, guest.media, stream)
            trial.album('flac', albums['FLAC']['album_id'], controls=True)
            sleep(3)
            trial.home('settled')


if __name__ == '__main__':
    main()
