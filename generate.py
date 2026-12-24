"""Python client for the local studio. No third-party packages required."""
import argparse
import time
import json
from engine import call

URL = 'http://127.0.0.1:8765/api/jobs'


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
