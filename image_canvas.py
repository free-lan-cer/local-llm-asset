"""Extend the environment without asking diffusion to redraw the subject."""
import math
import re

import numpy as np
from PIL import Image, ImageFilter, ImageOps

import engine
import image_reference


def edge_frame(image, size, horizontal, feather):
    """Return an RGB context and a one-axis mask, opaque over the original."""
    w,h = size
    dx,dy = (w-image.width)//2,(h-image.height)//2
    padding = ((dy,h-image.height-dy),(dx,w-image.width-dx),(0,0))
    frame = Image.fromarray(np.pad(np.asarray(image),padding,mode='symmetric'))
    start,length,n = (dx,image.width,w) if horizontal else (dy,image.height,h)
    u = np.arange(n)-start
    distance = np.minimum(u,length-1-u)
    a = np.clip((distance+1)/max(1,min(feather,length/4)),0,1)
    values = np.rint(255*a*a*(3-2*a)).astype('uint8')
    mask = Image.fromarray(values[None,:] if horizontal else values[:,None])
    return frame,mask.resize(size,Image.Resampling.NEAREST)


def background(image, size, horizontal, spec, plan, update):
    # The mask and context are supplied together via ComfyUI LoadImage's inverse alpha.
    w,h = size
    scale = min(1.0,math.sqrt(1_160_000/(w*h)),1536/max(w,h))
    work = tuple(max(8,round(x*scale/8)*8) for x in size)
    context = ImageOps.contain(image,work,Image.Resampling.LANCZOS)
    frame,mask = edge_frame(context,work,horizontal,32)
    # Suppress mirrored objects in the initialization, while retaining local color.
    frame = Image.composite(frame,frame.filter(ImageFilter.GaussianBlur(22)),mask)
    frame.putalpha(mask)
    medium = {'render':'3D CGI, physically based materials, soft shadows',
              'anime':'anime scenery, detailed background art', 'pixel':'pixel art'}.get(plan['medium'],'')
    positive = ', '.join(filter(None,('continuous environment, matching perspective, background only',
                                      plan.get('scenery'),medium,'consistent lighting, no humans')))
    negative = 'person, character, face, body, limbs, figure, duplicate, reflection of a person, split screen, frame, text, watermark, border, collage'
    if spec.get('negative'):
        negative += ', '+spec['negative']
    update('배경 이어 그리기 · '+('좌우' if horizontal else '위아래'))
    with image_reference.comfy_input(frame,work) as name:
        graph = engine.workflow(positive,negative,*work,spec['seed'],spec['steps'],
                                checkpoint=plan['checkpoint'],source=name,denoise=.89)
        graph['9'] = dict(class_type='SetLatentNoiseMask',inputs=dict(samples=['4',0],mask=['8',1]))
        graph['5']['inputs']['latent_image'] = ['9',0]
        expanded = engine.render(graph)
    plan['outpaint'] = dict(axis='x' if horizontal else 'y',size=work,prompt=positive)
    return expanded


def extend(image, size, method, spec, plan, update):
    # Resize the character once, uniformly, independently of the outpainting pass.
    fitted = ImageOps.contain(image,size,method)
    if fitted.size==size:
        return fitted
    w,h = size
    horizontal = fitted.width<w
    gap = max(w-fitted.width,h-fitted.height)
    if gap<=max(4,round(.018*(w if horizontal else h))):
        # Small differences such as 768:1344 to 9:16 only need a few edge pixels.
        return edge_frame(fitted,size,horizontal,1)[0]
    # Work near the model's native resolution even for small exports.
    if horizontal:
        target = (round(image.height*w/h),image.height)
    else:
        target = (image.width,round(image.width*h/w))
    try:
        expanded = background(image,target,horizontal,spec,plan,update)
    except RuntimeError as exc:
        if not re.search('out of memory|outofmemory|allocation on device|not enough memory|메모리 부족',str(exc),re.I):
            raise
        update('메모리에 맞춰 배경만 다시 생성')
        factor = min(.7,math.sqrt(650_000/math.prod(target)),1152/max(target))
        expanded = background(image,tuple(round(x*factor) for x in target),horizontal,spec,plan,update)
    # Only the boundary is blended. Preserve native detail even at large exports.
    original,mask = edge_frame(fitted,size,horizontal,round(min(fitted.size)*.018))
    return Image.composite(original,expanded.resize(size,method),mask)
