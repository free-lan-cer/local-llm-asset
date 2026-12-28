"""Python client for the local studio. No third-party packages required."""
import argparse
import time
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request
from engine import call, local

URL = 'http://127.0.0.1:8765/api/jobs'


def upload_image(path):
    path = Path(path)
    length = path.stat().st_size
    if not 0 < length <= 32*1024*1024:
        raise ValueError('참고 이미지는 32 MB까지 올릴 수 있습니다.')
    with path.open('rb') as stream:
        req = Request('http://127.0.0.1:8765/api/image-reference', stream,
                      {'Content-Type':'application/octet-stream', 'Content-Length':str(length)})
        with local.open(req, timeout=60) as response:
            return json.load(response)['id']


def upload_reference(path):
    path = Path(path)
    length = path.stat().st_size
    if not 0 < length <= 256*1024*1024:
        raise ValueError('참고 음원은 최대 256 MB까지 업로드할 수 있습니다.')
    with path.open('rb') as stream:
        req = Request('http://127.0.0.1:8765/api/music-reference', stream,
                      {'Content-Type':'application/octet-stream', 'Content-Length':str(length),
                       'X-Asset-Name':quote(path.name)})
        with local.open(req, timeout=120) as response:
            return json.load(response)['id']


def generate(kind, prompt, **settings):
    ids = call(URL, dict(kind=kind,prompt=prompt,**settings))['ids']
    for job_id in ids:
        while True:
            job = call(URL+'/'+job_id)
            if job['status']=='done':
                yield job['file']
                break
            if job['status'] in ('error','cancelled'):
                raise RuntimeError(job['stage'])
            time.sleep(2)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('kind')
    parser.add_argument('prompt')
    parser.add_argument('--options',default='{}',help='Additional settings in JSON')
    args = parser.parse_args()
    for path in generate(args.kind,args.prompt,**json.loads(args.options)):
        print(path)
