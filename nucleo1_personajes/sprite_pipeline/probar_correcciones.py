from pathlib import Path

from PIL import Image, ImageDraw

from empaquetar_luchador import render_cell, upright_heights
from empaquetar_motor import SCALE_OVERRIDES

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'sprites_salida/cecilia_diaz/frames'
OUT = ROOT / 'sprites_salida/cecilia_diaz/prueba_pose'
OUT.mkdir(exist_ok=True)
CELL = 300
LABEL = 30
frames = sorted(BASE.glob('frame_*.png'))
images = [Image.open(p).convert('RGBA') for p in frames]
reference = float(__import__('statistics').median(upright_heights(images)))
scale = 250 / reference

rows = [
    ('Agachado', 76, 102, 'Agachado'),
    ('Punio_Abajo', 62, 62, 'Punio_Abajo'),
    ('Bloqueo_Bajo', 102, 102, 'Bloqueo_Bajo'),
    ('Agarrado', 89, 89, 'Agarrado'),
    ('Tumbar', 124, 124, 'Tumbar'),
    ('Patada_Abajo', 76, 76, 'Patada_Abajo'),
]
out = Image.new('RGB', (2 * CELL, len(rows) * (CELL + LABEL)), (40, 40, 40))
d = ImageDraw.Draw(out)
for row, (name, old_frame, new_frame, key) in enumerate(rows):
    factor = SCALE_OVERRIDES.get(key, 1.0)
    old, _ = render_cell(images[old_frame - 1], scale)
    new, _ = render_cell(images[new_frame - 1], scale * factor)
    old_b = old.getchannel('A').point(lambda v: 255 if v >= 96 else 0).getbbox()
    new_b = new.getchannel('A').point(lambda v: 255 if v >= 96 else 0).getbbox()
    def cell(im):
        bg = Image.new('RGBA', (CELL, CELL), (128, 128, 128, 255))
        bg.alpha_composite(im.resize((256, 256), Image.Resampling.NEAREST), (22, 22))
        return bg.convert('RGB')
    y = row * (CELL + LABEL)
    out.paste(cell(old), (0, y + LABEL))
    out.paste(cell(new), (CELL, y + LABEL))
    old_size = f'{old_b[2]-old_b[0]}x{old_b[3]-old_b[1]}' if old_b else '?'
    new_size = f'{new_b[2]-new_b[0]}x{new_b[3]-new_b[1]}' if new_b else '?'
    d.text((6, y + 6), f'ACTUAL · {name} F{old_frame:03d} · {old_size}', fill=(255, 220, 120))
    d.text((CELL + 6, y + 6), f'CORREGIDO · F{new_frame:03d} × {factor:.2f} · {new_size}', fill=(120, 220, 255))
path = OUT / 'correccion_agachado.png'
out.save(path)
print(path, out.size)

# GIFs de caminar: actual vs propuesta de 4 frames
def make_gif(name, indices, fps):
    imgs = []
    for idx in indices:
        im = Image.open(BASE / f'frame_{idx:03d}.png').convert('RGBA')
        bg = Image.new('RGBA', (256, 256), (128, 128, 128, 255))
        bg.alpha_composite(im)
        imgs.append(bg.convert('RGB'))
    path = OUT / name
    imgs[0].save(path, save_all=True, append_images=imgs[1:], duration=round(1000 / fps), loop=0, disposal=2)
    print(path, 'frames', indices, 'fps', fps)

make_gif('caminar_actual.gif', [7, 14, 18, 21, 17, 27], 7.5)
make_gif('caminar_propuesto.gif', [18, 19, 21, 22], 5.0)
