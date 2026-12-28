"""Asset Forge's original T-pose avatar. All coordinates in metres, Y up, +Z forward."""
from collections import defaultdict
from functools import lru_cache
import json
import struct
import uuid

import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


PALETTE = dict(hair='#343152', skin='#ffdbbb', coat='#394861', scarf='#33bab4', iris='#18adba',
               ink='#261f35', silver='#fcf1d9', gold='#ffd37b', blush='#ff928a',
               lining='#1b223c', mouth='#733347', glint='#fffdfa', ear='#ed8591')


class Avatar(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)
    name: str = Field(default='Lumi',min_length=1,max_length=50)
    author: str = Field(default='Local Artist',min_length=1,max_length=60)
    usage: Literal['personalNonProfit','personalProfit','corporation'] = 'personalProfit'
    ears: Literal['cat','human'] = 'cat'
    hair: str = Field(default=PALETTE['hair'],pattern='^#[0-9a-fA-F]{6}$')
    skin: str = Field(default=PALETTE['skin'],pattern='^#[0-9a-fA-F]{6}$')
    coat: str = Field(default=PALETTE['coat'],pattern='^#[0-9a-fA-F]{6}$')
    scarf: str = Field(default=PALETTE['scarf'],pattern='^#[0-9a-fA-F]{6}$')
    iris: str = Field(default=PALETTE['iris'],pattern='^#[0-9a-fA-F]{6}$')


def skeleton():
    bones = {}
    def add(name,parent,*pos):
        bones[name]=(parent,np.array(pos))
    add('hips',None,0,.515,0)
    add('spine','hips',0,.588,0)
    add('chest','spine',0,.694,0)
    add('neck','chest',0,.818,0)
    add('head','neck',0,.89,0)
    for side,s in [('left',1),('right',-1)]:
        add(side+'Shoulder','chest',s*.066,.769,0)
        add(side+'UpperArm',side+'Shoulder',s*.151,.769,0)
        add(side+'LowerArm',side+'UpperArm',s*.347,.769,0)
        add(side+'Hand',side+'LowerArm',s*.518,.769,0)
        add(side+'UpperLeg','hips',s*.081,.492,0)
        add(side+'LowerLeg',side+'UpperLeg',s*.081,.285,.008)
        add(side+'Foot',side+'LowerLeg',s*.081,.088,0)
        add(side+'Toes',side+'Foot',s*.081,.045,.089)
    return bones


VISEME = {'aa':(.029,.026),'ih':(.034,.011),'ou':(.015,.018),'ee':(.038,.014),
          'oh':(.022,.026),'happy':(.042,.019),'surprised':(.016,.021),'relaxed':(.022,.004)}
EXPRESSIONS = ['blink','blinkLeft','blinkRight',*VISEME]


def mesh_tools():
    # Each part is a stack of elliptical sections: center x/y/z and x/z radii.
    groups=defaultdict(list)

    def loft(bone,mat,rows,axis=0,twist=0,face='',n=18,pleats=0):
        xyz=np.asarray(rows,float)
        a=np.arange(n)*2*np.pi/n
        points=np.repeat(xyz[:,:3],n,axis=0)
        radius=1+.045*np.cos(pleats*a) if pleats else 1
        points[:,0]+=np.outer(xyz[:,3],radius*np.cos(a)).ravel()
        points[:,2]+=np.outer(xyz[:,4],radius*np.sin(a)).ravel()
        if axis or twist:
            angle=axis+twist
            cs,sn=np.cos(angle),np.sin(angle)
            center=xyz[:,:2].mean(0)
            points[:,:2]=(points[:,:2]-center)@np.array([[cs,sn],[-sn,cs]])+center
        i=np.arange(n*(len(rows)-1))
        j=i-i%n+(i+1)%n
        triangles=np.concatenate([np.stack([i,i+n,j],1),np.stack([j,i+n,j+n],1)])
        i=np.arange(1,n-1)
        cap=np.stack([i*0,i,i+1],1)
        triangles=np.concatenate([triangles,cap,cap[:,::-1]+(len(rows)-1)*n])
        groups[('Face' if face else 'Outfit',mat)].append((bone,points,triangles,face))

    def ball(bone,mat,pos,r,twist=0,face='',n=18):
        x,y,z=pos
        rows=[(x,y+r[1]*np.sin(a),z,r[0]*np.cos(a),r[2]*np.cos(a))
              for a in np.linspace(-1.56,1.56,max(9,n//2+1))]
        loft(bone,mat,rows,twist=twist,face=face,n=n)

    def band(bone,mat,x,y,z,w,h,d):
        loft(bone,mat,[(x,y-h,z,w*.95,d*.95),(x,y-h*.78,z,w,d),
                        (x,y+h*.78,z,w,d),(x,y+h,z,w*.95,d*.95)])

    def star(bone,x,y,z,r,mat='gold'):
        for tilt in [0,np.pi/2]:
            ball(bone,mat,(x,y,z),(r*.33,r,r*.24),tilt,n=12)

    return groups,loft,ball,band,star


def geometry(cat, customize=None):
    groups,loft,ball,band,star = mesh_tools()
    # Tailored coat, cape and scarf.
    ball('spine','coat',(0,.635,0),(.142,.149,.097))
    ball('chest','coat',(0,.733,0),(.177,.09,.112))
    ball('neck','skin',(0,.835,0),(.064,.085,.061))
    loft('chest','lining',[(0,.383,-.141,.235,.042),(0,.415,-.14,.245,.047),
                           (0,.65,-.096,.194,.046),(0,.795,-.049,.128,.05)])
    loft('chest','gold',[(0,.396,-.143,.244,.046),(0,.41,-.142,.249,.047)])
    loft('hips','coat',[(0,.405,0,.184,.136),(0,.437,0,.188,.14),
                        (0,.514,0,.159,.112),(0,.599,0,.132,.09)])
    loft('hips','gold',[(0,.417,0,.189,.14),(0,.431,0,.19,.142)])
    band('hips','lining',0,.563,0,.151,.023,.107)
    band('hips','gold',0,.563,.107,.035,.026,.011)
    band('hips','coat',0,.563,.117,.021,.015,.005)
    for y in (.621,.666,.711):
        ball('spine' if y<.65 else 'chest','gold',(0,y,.1 if y<.65 else .112),(.011,.011,.008))
    ball('chest','scarf',(0,.79,0),(.188,.058,.142))
    ball('chest','scarf',(0,.759,.012),(.176,.042,.13),-.082)
    loft('chest','scarf',[(-.141,.553,.106,.008,.006),(-.118,.583,.112,.04,.014),
                           (-.093,.74,.119,.036,.021),(-.068,.789,.1,.029,.02)])
    star('chest',-.075,.762,.157,.042)
    for side,s in [('left',1),('right',-1)]:
        upper,lower,hand=[side+suffix for suffix in ('UpperArm','LowerArm','Hand')]
        ball(upper,'coat',(s*.24,.769,0),(.144,.073,.079))
        ball(upper,'gold',(s*.19,.769,0),(.016,.075,.078))
        ball(lower,'coat',(s*.415,.769,0),(.12,.066,.071))
        ball(lower,'scarf',(s*.485,.769,0),(.036,.07,.076))
        ball(lower,'gold',(s*.507,.769,0),(.012,.067,.071))
        ball(hand,'lining',(s*.565,.769,0),(.069,.042,.054))
        ball(hand,'lining',(s*.557,.756,.042),(.033,.026,.028))
        star(hand,s*.565,.769,.079,.017)
        thigh,shin,foot=[side+suffix for suffix in ('UpperLeg','LowerLeg','Foot')]
        x=s*.081
        ball(thigh,'lining',(x,.392,0),(.069,.149,.071))
        ball(shin,'lining',(x,.202,.004),(.056,.13,.059))
        band(shin,'coat',x,.165,.003,.066,.087,.069)
        band(shin,'gold',x,.239,.003,.071,.011,.073)
        band(shin,'scarf',x,.214,.003,.068,.008,.071)
        ball(foot,'coat',(x,.074,.031),(.069,.065,.104))
        band(foot,'lining',x,.023,.031,.072,.023,.111)
        star(shin,x,.165,.073,.022)

    head='head'
    def h(mat,pos,r,tilt=0,face='',n=20):
        ball(head,mat,pos,r,tilt,face,n)
    # Round face, hair cap, individual swept locks and ear tufts.
    h('hair',(0,1.104,-.043),(.272,.261,.232),n=40)
    h('skin',(0,1.067,.021),(.242,.224,.218),n=48)
    for side,s in [('Left',1),('Right',-1)]:
        h('skin',(s*.233,1.026,.012),(.043,.055,.033))
        h('gold',(s*.247,.978,.032),(.011,.025,.012))
        star(head,s*.247,.946,.03,.022)
        if cat:
            for mat,z,m in [('hair',0,1),('ear',.063,.63)]:
                loft(head,mat,[(s*.161,1.25,z,.093*m,.072*m),(s*.189,1.313,z,.081*m,.063*m),
                               (s*.223,1.383,z*.82,.047*m,.042*m),
                               (s*.238,1.396+.064*m,z*.43,.004,.004)])
        h('hair',(s*.227,1.041,-.075),(.073,.197,.11),s*.068)
        loft(head,'hair',[(s*.214,.911,.095,.005,.005),(s*.216,.974,.101,.037,.042),
                          (s*.212,1.073,.11,.05,.071),(s*.187,1.196,.118,.063,.073),
                          (s*.123,1.286,.091,.066,.059),(s*.076,1.322,.05,.028,.019)])
        eye='eye'+side
        # Eye and eyelid components share the same blink deformation.
        h('ink',(s*.089,1.056,.218),(.052,.066,.011),-s*.08,eye)
        h('glint',(s*.089,1.051,.222),(.048,.06,.011),-s*.08,eye)
        h('ink',(s*.085,1.055,.23),(.038,.058,.009),0,eye)
        h('iris',(s*.085,1.049,.234),(.034,.05,.008),0,eye)
        h('ink',(s*.085,1.065,.24),(.022,.037,.006),0,eye)
        h('glint',(s*.074,1.086,.246),(.012,.014,.003),0,eye)
        h('glint',(s*.097,1.026,.244),(.006,.007,.003),0,eye)
        h('ink',(s*.124,1.099,.226),(.031,.007,.004),s*.48,eye)
        h('hair',(s*.09,1.14,.21),(.041,.007,.006),s*.1)
        h('blush',(s*.131,.979,.186),(.031,.01,.009),s*.08)
    h('mouth',(0,.977,.225),(.024,.005,.005),0,'mouth')
    h('skin',(0,1.016,.234),(.011,.009,.009))
    for x,y,dx in [(-.159,1.105,.116),(-.096,1.153,.091),(-.017,1.107,.084),
                   (.065,1.164,.056),(.155,1.113,-.066)]:
        z=.24-1.18*x*x
        loft(head,'hair',[(x,y,z,.002,.003),(x+dx*.22,y+.043,z-.002,.037,.024),
                          (x+dx*.52,1.228,z-.03,.066,.048),(x*.5,1.297,.128,.08,.065),
                          (x*.3,1.342,.062,.063,.056),(0,1.354,.013,.039,.032)])
    h('hair',(-.035,1.364,-.008),(.023,.069,.018),.89)
    star(head,-.184,1.172,.226,.037)
    star(head,-.142,1.196,.235,.018,'silver')
    if customize is not None:
        customize(loft, ball, band, star)
    return groups

def shape(points, face, key):
    moved=points.copy()
    if face.startswith('eye'):
        x=abs(points[:,0])-.089
        if key in ('blink','blink'+face[3:],'happy','relaxed'):
            factor=.075 if key!='relaxed' else .35
            moved[:,1]=1.052+(points[:,1]-1.052)*factor
            if key in ('happy','relaxed'):
                moved[:,1]+=.012-5*x*x
            # Bring the dark eyelid above the other eye parts.
            moved[:,2]=.245-(points[:,2]-.215)*.26
        if key=='surprised':
            moved[:,1]=1.055+(points[:,1]-1.055)*1.13
    elif face=='mouth':
        x=points[:,0]/.024
        if key in VISEME:
            w,h=VISEME[key]
            moved[:,0]*=w/.024
            moved[:,1]=.977+(points[:,1]-.977)*h/.005-.33*h
            if key in ('happy','relaxed','ee'):
                moved[:,1]+=.012*x*x
    return moved-points


def normal_vectors(v,t):
    normals=np.zeros_like(v)
    a,b,c=v[t[:,0]],v[t[:,1]],v[t[:,2]]
    area=np.cross(b-a,c-a)
    for k in range(3):
        np.add.at(normals,t[:,k],area)
    return normals/np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-20)


@lru_cache(maxsize=2)
def template(cat):
    bones=skeleton()
    nodes=[]
    lookup={key:i for i,key in enumerate(bones)}
    for key,(parent,pos) in bones.items():
        node=dict(name=key,translation=(pos-bones[parent][1] if parent else pos).tolist())
        if parent:
            nodes[lookup[parent]].setdefault('children',[]).append(len(nodes))
        nodes.append(node)
    meshes,views,items,raw=[],[],[],bytearray()
    def array(data,kind,dtype='<f4',bounds=False):
        v=np.array(data,dtype=dtype)
        view=len(views)
        raw.extend(bytes(-len(raw)%4))
        views.append(dict(buffer=0,byteOffset=len(raw),byteLength=v.nbytes))
        raw.extend(v.tobytes())
        item=dict(bufferView=view,componentType={'<f4':5126,'<u2':5123}[dtype],count=len(v),type=kind)
        if bounds:
            item.update(min=v.min(0).tolist(),max=v.max(0).tolist())
        items.append(item)
        return len(items)-1
    bind=np.tile(np.eye(4),(len(bones),1,1))
    for i,(_,pos) in enumerate(bones.values()):
        bind[i,3,:3]=-pos
    skin=dict(name='LumiRig',inverseBindMatrices=array(bind,'MAT4'),skeleton=0,joints=list(lookup.values()))
    expressions={key:{'morphTargetBinds':[]} for key in EXPRESSIONS}
    roots=[0]
    for (group,material),parts in geometry(cat).items():
        pos,tri,joints=[],[],[]
        count=0
        for bone,p,t,_ in parts:
            pos.append(p)
            tri.append(t+count)
            count+=len(p)
            joints.extend([[lookup[bone],0,0,0]]*len(p))
        v=np.vstack(pos)
        t=np.vstack(tri)
        attributes=dict(POSITION=array(v,'VEC3',bounds=True),NORMAL=array(normal_vectors(v,t),'VEC3'),
                        JOINTS_0=array(joints,'VEC4','<u2'),WEIGHTS_0=array([[1,0,0,0]]*len(v),'VEC4'))
        prim=dict(attributes=attributes,indices=array(t.ravel(),'SCALAR','<u2'),material=list(PALETTE).index(material))
        mesh=dict(name=group+'_'+material,primitives=[prim])
        if group=='Face':
            targets=[]
            names=[]
            for key in EXPRESSIONS:
                delta=np.vstack([shape(p,face,key) for _,p,_,face in parts])
                if not np.any(delta):
                    continue
                expressions[key]['morphTargetBinds'].append(dict(node=len(nodes),index=len(targets),weight=1.0))
                targets.append(dict(POSITION=array(delta,'VEC3',bounds=True)))
                names.append(key)
            prim['targets']=targets
            mesh.update(weights=[0]*len(targets),extras={'targetNames':names})
        roots.append(len(nodes))
        nodes.append(dict(name=mesh['name'],mesh=len(meshes),skin=0))
        meshes.append(mesh)
    raw.extend(bytes(-len(raw)%4))
    vrm=dict(specVersion='1.0',humanoid=dict(humanBones={k:{'node':i} for k,i in lookup.items()}),
             expressions=dict(preset=expressions))
    doc=dict(asset={'version':'2.0','generator':'Asset Forge'},scene=0,scenes=[dict(nodes=roots)],
             nodes=nodes,meshes=meshes,accessors=items,bufferViews=views,skins=[skin],
             buffers=[dict(byteLength=len(raw))],extensionsUsed=['VRMC_vrm'])
    return doc,vrm,bytes(raw)


def build(spec):
    doc,vrm,raw=template(spec.ears=='cat')
    meta=dict(name=spec.name,version='1.0',authors=[spec.author],
              licenseUrl='https://vrm.dev/licenses/1.0/',avatarPermission='onlyAuthor',
              commercialUsage=spec.usage,allowRedistribution=False,modification='allowModification',
              creditNotation='unnecessary')
    palette=PALETTE|spec.model_dump(include={'hair','skin','coat','scarf','iris'})
    materials=[]
    for name,code in palette.items():
        srgb=np.array(list(bytes.fromhex(code[1:])))/255.
        linear=np.where(srgb<.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
        materials.append(dict(name=name,pbrMetallicRoughness=dict(baseColorFactor=linear.tolist()+[1.],
                              metallicFactor=0.,roughnessFactor=.8)))
    payload=dict(doc,materials=materials,extensions={'VRMC_vrm':dict(vrm,meta=meta)})
    js=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
    js+=b' '*(-len(js)%4)
    return (struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(raw),len(js),b'JSON')+js+
            struct.pack('<I4s',len(raw),b'BIN\x00')+raw)


def export(spec,root):
    directory=root/'avatar'
    directory.mkdir(parents=True,exist_ok=True)
    if directory.resolve().parent!=root.resolve():
        raise ValueError('저장 폴더의 연결 경로를 확인하세요.')
    stem='avatar_'+uuid.uuid4().hex[:16]
    path=directory/(stem+'.vrm')
    data=build(spec)
    with path.open('xb') as out:
        out.write(data)
    with path.with_suffix('.json').open('x',encoding='utf8') as out:
        out.write(spec.model_dump_json(indent=2))
    return dict(file=str(path),size=len(data),id=stem)

