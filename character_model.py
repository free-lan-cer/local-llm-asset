"""Local text-to-GLB. Gemma chooses parameters for the studio's original mesh generator."""
from collections import defaultdict
import json
import re
import struct

import numpy as np
from PIL import Image, ImageDraw

import avatar
import character_shapes
import engine
import image_reference
from image_plan import schema


COLORS = ('hair','iris','skin','coat','scarf','gold','lining','skirt','sleeve','shoes','wing')
DESIGN = schema(build='chibi regular tall broad', face='round tapered square', eyes='round almond narrow',
                ears='human elf cat', hair_style='bob long twin ponytail braid cropped bald',
                fringe='swept parted blunt', head_size='small medium large',
                headwear='none wizard crown horns bow bonnet headband',
                outfit='coat armor robe dress apron tunic suit',
                hem='short knee long pants', sleeves='short long detached puff bare',
                skirt_shape='straight flared bell layered', trim='plain frills braid',
                footwear='shoes ankle_boots high_boots', waist_bow='none front back',
                collar='none ribbon tie scarf', wings='none bat feather',
                wing_span='compact medium wide',
                item='none sword staff moon_staff spear wand broom dagger book',
                **dict.fromkeys(COLORS,''))
for name in COLORS:
    DESIGN['properties'][name]['pattern'] = '^#[a-fA-F0-9]{6}$'

DIRECTOR = """Design one stylized game character. If an image is attached, study only the main
character. Match visible proportions, silhouette, clothing, hairstyle, face, colors, headwear and
accessories. Ignore background, shadows and effects. Apply explicit requested changes.
Without an image, use the description, using any named character to infer missing details.
Choose regular proportions unless chibi, SD, tall or broad is indicated. Use bob for short hair.
Match the visible outline. For head_size choose large for 4-5 heads tall, medium for 6,
small for 7-8. Fringe describes the bangs. Use bell for a rounded, voluminous skirt, layered
for multi-tiered skirts. Use frills for ruffled or lace edges, braid for contrasting piping.
Use wide when wings span at least the character height, compact for small shoulder wings.
Match the shoes or boots, visible bows, and sleeve shape. Use plain and none for absent details.
Use a wizard hat for a pointed witch hat. Use moon_staff for a crescent scepter.
Use bow for a large hair ribbon, bonnet for a frilled cap and headband for a maid headdress.
Choose apron for maid outfits and dress with detached sleeves for sleeveless dresses with
separate arm covers. Choose hem pants for trousers. Use none for absent equipment and wings.
Colors must be sRGB #RRGGBB. coat is the top, skirt the lower garment, sleeve the sleeves,
scarf the ribbon/tie/secondary accent, gold the decorative trim, lining the stockings or trousers.
Choose contrasting shades only where unspecified. Use natural skin unless directed."""


def design(spec):
    guide = image_reference.load(spec.get('image_reference'))
    instruction = DIRECTOR
    if guide is not None:
        # Small colored ribbons and trim can be washed out by vision-model resizing.
        sample = guide.copy()
        sample.thumbnail((384,512),Image.Resampling.LANCZOS)
        quantized = sample.quantize(colors=36, dither=Image.Dither.NONE)
        palette = quantized.getpalette()
        swatches = ['#'+bytes(palette[i*3:i*3+3]).hex() for count,i in sorted(quantized.getcolors(),reverse=True)
                    if count>3]
        instruction += (' Prefer these colors sampled from the reference for matching visible materials. '
                        'Ignore colors belonging to background, highlights or shadows. '
                        'Explicit color changes requested by the user take priority. '+', '.join(swatches))
    result = engine.gemma(spec['prompt'], instruction, DESIGN, 0 if guide else spec['seed'], context=6144,
                          image=guide, output_tokens=900, visual=True)
    for k, rule in DESIGN['properties'].items():
        value = result.get(k)
        if k in COLORS:
            if not isinstance(value,str) or not re.fullmatch(rule['pattern'],value):
                raise ValueError('Gemma가 유효한 색상을 반환하지 못했습니다.')
        elif value not in rule['enum']:
            raise ValueError('Gemma가 지원되는 캐릭터 부품을 선택하지 못했습니다.')
    if result['outfit'] in ('dress','apron','robe') and result['hem']=='pants':
        result['hem'] = 'long' if result['outfit']=='robe' else 'knee'
    return result


def additions(d, loft, ball, band, star):
    head = 'head'
    for sign in (-1,1):
        if d['ears']=='elf':
            loft(head,'skin',[(sign*.224,1.003,0,.03,.02),(sign*.257,1.06,0,.046,.027),
                               (sign*.359,1.16,-.012,.002,.002)])
        if d['hair_style']=='twin':
            ball(head,'scarf',(sign*.24,1.2,-.084),(.06,.055,.07))
            loft(head,'hair',[(sign*.39,.68,-.16,.003,.002),(sign*.335,.81,-.18,.068,.068),
                              (sign*.304,1.09,-.14,.087,.09),(sign*.256,1.21,-.085,.052,.058)])
        if d['headwear']=='horns':
            loft(head,'gold',[(sign*.17,1.24,.01,.085,.068),(sign*.24,1.35,0,.05,.044),
                              (sign*.25,1.43,0,.032,.032),(sign*.19,1.53,.01,.002,.002)])
        if d['outfit']=='armor':
            ball('chest','gold',(sign*.2,.766,0),(.113,.093,.12))
            ball('chest','coat',(sign*.2,.784,0),(.109,.09,.119))
            star('chest',sign*.208,.78,.117,.033)
    if d['hair_style']=='long':
        loft(head,'hair',[(0,.54,-.227,.154,.046),(0,.59,-.23,.249,.065),
                          (0,.96,-.164,.258,.122),(0,1.21,-.12,.21,.11)],n=30)
    elif d['hair_style']=='ponytail':
        band(head,'scarf',0,1.21,-.23,.078,.04,.075)
        loft(head,'hair',[(0,.7,-.37,.009,.012),(0,.955,-.335,.091,.088),
                          (0,1.206,-.31,.074,.075),(0,1.249,-.235,.036,.033)])
    if d['headwear']=='wizard':
        band(head,'coat',0,1.245,0,.41,.021,.38)
        band(head,'gold',0,1.24,0,.413,.006,.383)
        loft(head,'coat',[(0,1.257,0,.277,.26),(-.046,1.451,-.042,.188,.171),
                          (-.015,1.605,-.07,.108,.102),(.127,1.688,-.09,.052,.053),
                          (.263,1.706,-.09,.004,.004)],n=32)
        band(head,'scarf',-.008,1.302,-.009,.267,.037,.249)
        star(head,-.042,1.31,.25,.064)
    elif d['headwear']=='crown':
        band(head,'gold',0,1.311,0,.197,.045,.171)
        for i in range(7):
            a = 2*np.pi*i/7
            x,z = .164*np.sin(a),.144*np.cos(a)
            loft(head,'gold',[(x,1.34,z,.081,.069),(x*1.21,1.46,z*1.21,.004,.004)],n=8)
        ball(head,'iris',(0,1.346,.178),(.026,.042,.015))
    # Accessories in their own mesh, aligned with the lowered hand.
    item = d['item']
    x,z = -.359,.077
    if item in ('staff','moon_staff','spear'):
        band('Weapon','gold',x,.60,z,.014,.58,.014)
        band('Weapon','lining',x,.418,z,.021,.112,.021)
        band('Weapon','gold',x,.061,z,.022,.046,.022)
        if item=='spear':
            loft('Weapon','silver',[(x,1.12,z,.022,.02),(x,1.22,z,.063,.026),(x,1.51,z,.002,.002)],n=4)
        elif item=='moon_staff':
            for a in np.linspace(-1.5,2.46,19):
                size=.022*(1-.68*abs(a)/2.5)
                ball('Weapon','gold',(x-.102*np.cos(a),1.257+.102*np.sin(a),z),
                     (size,size*1.4,size),n=12)
            star('Weapon',x+.008,1.255,z,.071,'scarf')
        else:
            band('Weapon','gold',x,1.152,z,.057,.022,.057)
            loft('Weapon','scarf',[(x,1.164,z,.019,.016),(x,1.239,z,.064,.056),(x,1.367,z,.004,.004)],n=6)
    elif item in ('sword','dagger'):
        band('Weapon','lining',x,.418,z,.023,.115,.023)
        band('Weapon','gold',x,.523,z,.109,.017,.03)
        end = .83 if item=='dagger' else 1.27
        loft('Weapon','silver',[(x,.53,z,.042,.021),(x,end-.12,z,.049,.022),(x,end,z,.002,.002)],n=4)
        star('Weapon',x,.539,z+.033,.043,'scarf')


def geometry(d):
    parts,loft,ball,band,star = avatar.mesh_tools()
    character_shapes.sculpt(d,loft,ball,band,star)
    if d['wings']=='bat':
        for side in (-1,1):
            v,t = character_shapes.membrane(side,loft)
            parts[('Outfit','wing')].append(('Wings',v,t,''))
    additions(d,loft,ball,band,star)
    pieces = defaultdict(list)
    for (_,material), group in parts.items():
        for bone, points, triangles, face in group:
            if face=='surface':
                # Conform eyes, lashes and brows to the face instead of floating planes.
                height = points[:,1]
                rows = character_shapes.jaw_profile(d['face'])
                yc,zc,rx,rz = np.asarray(rows).T[1:]
                u = points[:,0]/np.interp(height,yc,rx)
                surface = np.interp(height,yc,zc)+np.interp(height,yc,rz)*np.sqrt(np.maximum(0,1-u*u))
                points[:,2] += surface-.222
            if bone=='Weapon' and d['item'] in ('staff','moon_staff','spear','broom','wand'):
                # Lean the tip away from wide hat brims, pivoting at the grip.
                points[:,0] -= .19*(points[:,1]-.41)
            if bone.endswith(('Arm','Hand')):
                sign = 1 if bone.startswith('left') else -1
                center = np.array([sign*.155,.769])
                angle = -sign*1.057
                c,s = np.cos(angle),np.sin(angle)
                points[:,:2] = (points[:,:2]-center) @ np.array([[c,s],[-s,c]])+center
            if bone=='Wings':
                span = {'compact':.69,'medium':1.,'wide':1.48}[d['wing_span']]
                points[:,0] *= span
                points[:,1] = .76+(points[:,1]-.76)*(.5+.5*span)
            if d['build']!='chibi':
                head_scale,neck,waist,width = {'regular':(.52,1.28,.84,1.0),'tall':(.46,1.5,.99,.95),
                                             'broad':(.55,1.33,.83,1.23)}[d['build']]
                if bone=='head':
                    head_scale *= {'small':.88,'medium':1.,'large':1.22}[d['head_size']]
                    points = (points-[0,.844,0])*head_scale+[0,neck,0]
                else:
                    points[:,[0,2]] *= width
                    points[:,1] = np.interp(points[:,1],[0,.52,.844,1.8],[0,waist,neck,neck+1.1])
            pieces[(bone,material)].append((points,triangles))
    for (bone,material), group in pieces.items():
        offset = 0
        triangles = []
        for p,t in group:
            triangles.append(t+offset)
            offset += len(p)
        yield bone, material, np.vstack([p for p,_ in group]), np.vstack(triangles)


def build(d):
    """Write static glTF 2.0 primitives, embedded materials, Y up, metres."""
    d = character_shapes.defaults(d)
    palette = avatar.PALETTE | {k:d[k] for k in COLORS}
    meshes, materials, views, items, raw = {}, [], [], [], bytearray()
    def array(v, kind, index=False):
        a = np.asarray(v, dtype='<u2' if index else '<f4')
        raw.extend(bytes(-len(raw)%4))
        views.append(dict(buffer=0,byteOffset=len(raw),byteLength=a.nbytes,target=34963 if index else 34962))
        raw.extend(a.tobytes())
        item = dict(bufferView=len(views)-1,componentType=5123 if index else 5126,count=len(a),type=kind)
        if kind=='VEC3':
            item.update(min=a.min(axis=0).tolist(),max=a.max(axis=0).tolist())
        items.append(item)
        return len(items)-1
    pieces = list(geometry(d))
    used = {material for _,material,_,_ in pieces}
    material_ids = {}
    for name,code in palette.items():
        if name not in used:
            continue
        material_ids[name] = len(materials)
        rgb = np.frombuffer(bytes.fromhex(code[1:]),dtype=np.uint8)/255.
        linear = np.where(rgb<.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        metal = name in ('silver','gold')
        roughness = {'skin':.62,'iris':.24,'glint':.26,'hair':.48,'shoes':.49,'lining':.73}.get(name,.84)
        materials.append(dict(name=name,pbrMetallicRoughness=dict(baseColorFactor=[*linear,1.],
                              metallicFactor=.4 if metal else 0.,roughnessFactor=.34 if metal else roughness)))
    faces = []
    for bone,material,v,t in pieces:
        normal = avatar.normal_vectors(v,t)
        attributes = dict(POSITION=array(v,'VEC3'),NORMAL=array(normal,'VEC3'))
        mesh = meshes.setdefault(bone,dict(name=bone,primitives=[]))
        mesh['primitives'].append(dict(attributes=attributes,indices=array(t.ravel(),'SCALAR',True),
                                       material=material_ids[material]))
        faces.append((v[t],normal[t].mean(axis=1),palette[material]))
    raw.extend(bytes(-len(raw)%4))
    doc = dict(asset={'version':'2.0','generator':'Asset Forge'}, scene=0,
               scenes=[dict(nodes=list(range(len(meshes))))],meshes=list(meshes.values()),
               nodes=[dict(name=k,mesh=i) for i,k in enumerate(meshes)],accessors=items,
               buffers=[dict(byteLength=len(raw))],bufferViews=views,materials=materials)
    js = json.dumps(doc,separators=(',',':')).encode()
    js += b' '*(-len(js)%4)
    buf = struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(raw),len(js),b'JSON')+js
    return buf+struct.pack('<I4s',len(raw),b'BIN\x00')+raw,faces


def thumbnail(faces, path):
    # CPU projection of the same geometry for the library and non-WebGL displays.
    canvas = Image.new('RGB',(720,720),'#20222e')
    draw = ImageDraw.Draw(canvas)
    # Cull rear-facing triangles only for the CPU thumbnail. Export the whole mesh.
    faces = [(v[n[:,2]>0],n[n[:,2]>0],color) for v,n,color in faces]
    vertices = np.concatenate([v for v,n,color in faces])
    extent = vertices[:,:,:2].reshape(-1,2)
    center = (extent.max(0)+extent.min(0))/2
    projected = (vertices[:,:,:2]-center)*[1,-1]*648/np.ptp(extent,axis=0).max()+360
    shades = []
    for v,n,color in faces:
        rgb = np.frombuffer(bytes.fromhex(color[1:]),dtype=np.uint8)
        lighting = .69+.37*np.maximum(0,n@[-.38,.57,.72])
        shades.append(np.clip(lighting[:,None]*rgb,0,255).astype(int))
    shades = np.vstack(shades).tolist()
    for i in np.argsort(vertices[:,:,2].mean(axis=1)):
        draw.polygon(projected[i].ravel().tolist(),fill=tuple(shades[i]))
    canvas.resize((360,360),Image.Resampling.LANCZOS).save(path,quality=90)


def create(spec,path,thumb,update):
    update('Gemma · 원화에서 캐릭터 특징 읽기' if spec.get('image_reference') else 'Gemma · 캐릭터 체형과 의상 설계')
    d = design(spec)
    update('입체 부품 조립 및 GLB 저장')
    buf,faces = build(d)
    thumbnail(faces,thumb)
    path.write_bytes(buf)
    return dict(model='Asset Forge GLB 3',triangles=sum(len(v) for v,n,color in faces),plan=d)
