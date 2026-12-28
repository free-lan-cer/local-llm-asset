"""Visual pipeline regression tests. No network, checkpoint or GPU required."""
import json
import struct
import unittest
from unittest.mock import patch

from PIL import Image

from assets import Spec
import character_model
import engine
import image_plan


def request(prompt, **kwargs):
    return Spec(kind='image', prompt=prompt, seed=31, **kwargs).model_dump()


class ImagePlanning(unittest.TestCase):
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
