"""Run a read-only check on the live studio and its completed assets."""
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image
import soundfile as sf
from engine import call


def verify():
    base = 'http://127.0.0.1:8765'
    state = call(base+'/api/state')
    h = state['health']
    readings = call(base+'/api/resources')
    for key in ('gpu','cpu'):
        assert 0<=readings[key]<=readings['peak'][key]<=100
    for key in ('vram','ram'):
        assert 0<=readings[key]<=readings['peak'][key]<=readings[key+'Total']
        assert 0<=readings[key+'Free']<=readings[key+'Total']
    print('Resource monitor OK')
    print(h)
    assert h['comfy'] and h['gemma']
    for url in ['/', '/app.js', '/style.css', '/logo.svg', '/avatar', '/avatar.js', '/avatar.css', '/three-vrm.js', '/model-view.js']:
        assert call(base+url,raw=True)
    for ears in ('human','cat'):
        model = call(base+'/avatar-'+ears+'.vrm',raw=True)
        tag,version,size,n,chunk = struct.unpack_from('<4sIII4s',model)
        assert (tag,version,size,chunk)==(b'glTF',2,len(model),b'JSON')
        gltf = json.loads(model[20:20+n])
        ext = gltf['extensions']['VRMC_vrm']
        assert ext['specVersion']=='1.0' and len(ext['humanoid']['humanBones'])==21
        presets = ext['expressions']['preset']
        assert len(presets)==11
        for expr in presets.values():
            assert expr['morphTargetBinds']
            for bind in expr['morphTargetBinds']:
                mesh = gltf['meshes'][gltf['nodes'][bind['node']]['mesh']]
                assert bind['index']<len(mesh['primitives'][0]['targets'])
    print('VRM 1.0 rig and expressions OK')
    kinds = set()
    for row in state['jobs']:
        assert row['status']!='error',row['stage']
        if row['status']!='done':
            continue
        spec = row['spec']
        full = call(base+'/api/jobs/'+row['id'])
        data = call(base+'/file/'+row['id'],raw=True)
        assert len(data)==row['size'] and Path(row['file']).read_bytes()==data
        if spec['kind']=='model':
            tag,version,length,n,chunk = struct.unpack_from('<4sIII4s',data)
            assert (tag,version,length,chunk)==(b'glTF',2,len(data),b'JSON')
            doc = json.loads(data[20:20+n])
            assert doc['meshes'] and doc['materials'] and row['meta']['triangles']>0
            Image.open(io.BytesIO(call(base+'/thumb/'+row['id'],raw=True))).verify()
        elif 'workflow' in full['details']:
            im = Image.open(io.BytesIO(data))
            assert im.size==(row['meta']['width'],row['meta']['height'])
            assert np.asarray(im.convert('L')).std()>3
            if spec['alpha']:
                assert im.mode=='RGBA' and im.getextrema()[3][0]<230
            Image.open(io.BytesIO(call(base+'/thumb/'+row['id'],raw=True))).verify()
        else:
            x,sr = sf.read(io.BytesIO(data))
            assert sr in (44100,48000) and x.shape[1]==2 and abs(len(x)/sr-row['meta']['seconds'])<.002
            assert np.isfinite(x).all() and x.std()>.001
            if full['details'].get('model','').startswith('stable_audio_3'):
                if row['meta'].get('audio_issue'):
                    print('Known invalid historical audio:', Path(row['file']).name)
                else:
                    assert np.max(np.abs(x.mean(axis=0)))<.25, row['id']
                    assert np.mean(np.abs(x)>=.9999)<.25, row['id']
        kinds.add(spec['kind'])
        print(Path(row['file']).name,row['meta'])
    print('Verified',len(kinds),'asset types')
    return kinds


if __name__=='__main__':
    verify()
