"""Visual pipeline regression tests. No network, checkpoint or GPU required."""
import json
import struct
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from PIL import Image

from assets import Spec
import character_model
import engine
import image_plan


def request(prompt, **kwargs):
    return Spec(kind='image', prompt=prompt, seed=31, **kwargs).model_dump()


class ImagePlanning(unittest.TestCase):
    def test_game_art_refines_existing_latent_and_preserves_reference(self):
        spec = request('knight in silver armor',visual_style='game',ai=False)
        guide = Image.new('RGB',(832,1216))
        plan = image_plan.make_plan(spec,{},guide_size=guide.size)
        with patch('image_reference.comfy_input',return_value=nullcontext('guide.png')), \
             patch.object(engine,'render',return_value=Image.new('RGB',(1040,1520))):
            image,graph = image_plan.render(spec,plan,lambda _:None,guide)
        self.assertEqual(graph['5']['inputs']['denoise'],.34)
        self.assertEqual(graph['9']['inputs']['samples'],['5',0])
        self.assertEqual(graph['10']['inputs']['latent_image'],['9',0])
        self.assertEqual(graph['6']['inputs']['samples'],['10',0])
        self.assertEqual(plan['refined'],image.size)
        self.assertEqual(image_plan.resize(image,spec,plan).size,guide.size)
        for options in (dict(image_refine=False),dict(render_3d=True),dict(prompt='pixel art knight')):
            self.assertFalse(image_plan.make_plan(dict(spec,**options),{})['detail_pass'])

    def test_game_art_oom_falls_back_without_changing_seed(self):
        spec = request('forest ruins',visual_style='game',ai=False)
        plan = image_plan.make_plan(spec,dict(subject='scene'))
        with patch.object(engine,'render',side_effect=[RuntimeError('CUDA out of memory'),'base']) as render:
            image,graph = image_plan.render(spec,plan,lambda _:None)
        self.assertEqual(image,'base')
        self.assertTrue(plan['memory_limited'])
        self.assertNotIn('10',graph)
        self.assertEqual(graph['5'],render.call_args_list[0].args[0]['5'])

    def test_translate_without_vision_review(self):
        spec = request('유리병 속의 은빛 나무',ai=False,visual_style='game')
        with patch.object(engine,'gemma',return_value=dict(subject='object',description='silver tree in glass')) as g:
            with patch.object(image_plan,'_briefs',image_plan.OrderedDict()):
                self.assertEqual(image_plan.interpret(spec,lambda _:None),({},''))
                brief,_ = image_plan.interpret(dict(spec,image_translate=True),lambda _:None,object())
        g.assert_called_once()
        self.assertIsNone(g.call_args.kwargs['image'])
        self.assertIn('silver tree in glass',image_plan.make_plan(spec,brief)['prompt'])

    def test_english_keeps_original_style(self):
        text = 'quiet forest at dusk, muted teal gouache'
        plan = image_plan.make_plan(request(text), dict(subject='scene',description='bright sun'))
        self.assertEqual(plan['prompt'], text)
        self.assertEqual(plan['native'], (1344,768))
        self.assertEqual(plan['checkpoint'], engine.CHECKPOINT)

    def test_full_figure_and_portrait(self):
        with patch('pathlib.Path.is_file', return_value=True):
            plan = image_plan.make_plan(request('전신, 여성 기사, 일본 애니'),
                                        dict(subject='object',description='portrait of a knight'))
        self.assertTrue(plan['full'])
        self.assertNotIn('portrait', plan['prompt'])
        self.assertEqual(plan['native'], (768,1344))
        self.assertEqual(plan['checkpoint'], engine.ANIME_CHECKPOINT)
        for text in ('상반신, 반실사 기사', '전신 말고 얼굴만', 'upper-body shot of a knight'):
            with self.subTest(text=text):
                plan = image_plan.make_plan(request(text), {})
                self.assertFalse(plan['full'])
                self.assertEqual(plan['checkpoint'], engine.CHECKPOINT)

    def test_render_routes_to_sdxl(self):
        plan = image_plan.make_plan(request('마법사 전신, 지팡이, 3D 렌더'), {})
        self.assertEqual(plan['native'], (832,1216))
        self.assertEqual(plan['medium'], 'render')
        self.assertEqual(plan['checkpoint'], engine.CHECKPOINT)

    def test_skill_icon_uses_its_own_composition(self):
        spec = Spec(kind='icon',prompt='ice mage spell').model_dump()
        plan = image_plan.make_plan(spec,dict(subject='character',aspect='tall'))
        self.assertEqual(plan['native'],(1024,1024))
        self.assertEqual(plan['output'],(256,256))
        self.assertFalse(plan['full'])
        self.assertIn('skill icon',plan['prompt'])
        self.assertEqual(image_plan.make_plan(dict(spec,width=64,height=64),{})['output'],(64,64))

    def test_render_styles_do_not_change_the_source_frame(self):
        spec = request('anime knight, full body',render_3d=True)
        a,b = [image_plan.make_plan(dict(spec,visual_style=profile),{},guide_size=(832,1216))
               for profile in ('anime','painted')]
        self.assertEqual(a['native'],b['native'])
        self.assertIn('stylized',a['prompt'])
        self.assertIn('semi-realistic',b['prompt'])

    def test_full_figure_is_never_center_cropped(self):
        spec = request('full body mage', width=96, height=96)
        plan = image_plan.make_plan(spec, {})
        w,h = plan['native']
        self.assertGreater(h,w)
        im = Image.new('RGBA', (w,h), '#0000ff')
        im.paste('#ff0000',(0,0,w,80))
        im.paste('#00ff00',(0,h-80,w,h))
        result = image_plan.resize(im,spec,plan)
        self.assertEqual(result.size,(96,96))
        self.assertEqual(result.getpixel((48,0)),(255,0,0,255))
        self.assertEqual(result.getpixel((48,95)),(0,255,0,255))
        self.assertEqual(result.getpixel((0,0))[3],0)

    def test_full_body_export_dimensions_do_not_change_noise_grid(self):
        for size in [(1920,1080),(1080,1920),(1024,1024)]:
            spec = request('floating knight with wings, full body',width=size[0],height=size[1])
            plan = image_plan.make_plan(spec,dict(subject='character',aspect='wide'))
            self.assertEqual(plan['native'],(896,1152))
            self.assertEqual(plan['output'],size)
            self.assertTrue(plan['front'])
            with patch.object(engine,'render',return_value='native') as render:
                image,graph = image_plan.render({**spec,'ai':False},plan,lambda _:None)
            self.assertEqual(image,'native')
            self.assertEqual(render.call_count,1)
            self.assertEqual(graph['6']['class_type'],'VAEDecode')
            self.assertNotIn('LatentUpscale',[n['class_type'] for n in graph.values()])

    def test_expand_masks_only_background_and_restores_pixels(self):
        src = Image.new('RGB',(96,128),'white')
        src.paste('red',(40,48,56,80))
        for size,axis in [((256,128),'x'),((96,256),'y')]:
            spec = request('full body knight',width=size[0],height=size[1])
            plan = image_plan.make_plan(spec,{})
            with patch('image_reference.comfy_input',return_value=nullcontext('context.png')) as encode, \
                 patch.object(engine,'render',return_value=Image.new('RGB',size,'green')) as render:
                out = image_plan.resize(src,spec,plan)
            self.assertEqual(plan['outpaint']['axis'],axis)
            mask = encode.call_args.args[0].getchannel('A')
            self.assertEqual(mask.getpixel((0,0)),0)
            self.assertEqual(mask.getpixel((mask.width//2,mask.height//2)),255)
            graph = render.call_args.args[0]
            self.assertEqual(graph['9']['inputs']['mask'],['8',1])
            self.assertEqual(graph['5']['inputs']['latent_image'],['9',0])
            self.assertEqual(out.size,size)
            self.assertEqual(out.getpixel((0,0)),(0,128,0))
            x,y = size[0]//2,size[1]//2
            self.assertEqual(out.crop((x-32,y-48,x+32,y+48)).tobytes(),src.crop((16,16,80,112)).tobytes())

    def test_render_retries_drawing_with_guide(self):
        spec = request('full body mage, cinematic anime illustration',render_3d=True)
        guide = Image.new('RGB',(768,1344))
        plan = image_plan.make_plan(spec,{},guide_size=guide.size)
        self.assertNotIn('illustration',plan['prompt'])
        self.assertIn('3D',plan['prompt'])
        with patch('image_reference.comfy_input',side_effect=lambda *_: nullcontext('source.png')), \
             patch.object(engine,'render',side_effect=['flat','volume']), \
             patch.object(image_plan,'check_frame',side_effect=[['flat'],['volumetric']]):
            image,graph = image_plan.render(spec,plan,lambda _:None,guide)
        self.assertEqual(image,'volume')
        self.assertEqual(graph['8']['inputs']['image'],'source.png')
        self.assertGreater(plan['denoise'],.60)

    def test_cut_frame_retries_once_and_records_actual_seed(self):
        spec = request('full body mage with a staff')
        plan = image_plan.make_plan(spec,{})
        with patch.object(engine,'render',side_effect=['first','second']) as render, \
             patch.object(image_plan,'check_frame',side_effect=[['visible','cut'],['visible','visible']]):
            img,graph = image_plan.render(spec,plan,lambda _:None)
        self.assertEqual(render.call_count,2)
        self.assertEqual(img,'second')
        self.assertEqual(plan['native'],(768,1344))
        self.assertEqual(graph['2']['inputs']['target_height'],1344)
        self.assertNotIn(graph['5']['inputs']['seed'],(31,32))
        self.assertFalse(plan['warning'])

    def test_missing_optional_checkpoint(self):
        with patch('pathlib.Path.is_file',return_value=False):
            plan = image_plan.make_plan(request('anime mage'),{})
        self.assertEqual(plan['checkpoint'],engine.CHECKPOINT)
        self.assertTrue(plan['warning'])


class StaticModel(unittest.TestCase):
    def test_embedded_geometry_and_materials(self):
        design = dict(build='regular', ears='elf', hair_style='long', headwear='crown',
                      outfit='armor', item='sword', **dict.fromkeys(character_model.COLORS,'#45819a'))
        data, faces = character_model.build(design)
        magic,version,length,n,tag = struct.unpack_from('<4sIII4s',data)
        self.assertEqual((magic,version,length,tag),(b'glTF',2,len(data),b'JSON'))
        gltf = json.loads(data[20:20+n])
        self.assertNotIn('skins',gltf)
        self.assertNotIn('uri',gltf['buffers'][0])
        self.assertIn('Weapon',[node['name'] for node in gltf['nodes']])
        primitives = [p for mesh in gltf['meshes'] for p in mesh['primitives']]
        self.assertEqual({p['material'] for p in primitives},set(range(len(gltf['materials']))))
        self.assertEqual(sum(len(v) for v,_,_ in faces)*3,
                         sum(gltf['accessors'][p['indices']]['count'] for p in primitives))


if __name__ == '__main__':
    unittest.main()
