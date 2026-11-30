"""Float readback with a compatible EXR fallback for Blender Render Result APIs."""
from pathlib import Path
import numpy as np


def read_render_pixels(output, width, height, report):
    import bpy
    image = bpy.data.images.get('Render Result')
    pixels = np.empty(width * height * 4, dtype=np.float32)
    if image is not None and len(image.pixels) == pixels.size:
        image.pixels.foreach_get(pixels)
        return pixels, 'direct'
    # Some Blender versions do not expose Render Result pixels through Python.
    # Save only in that case, retaining full linear float precision.
    path = Path(output).with_suffix('.exr')
    loaded = None
    try:
        if image is None:
            raise RuntimeError('OptiX render produced no Render Result')
        report('readback', 'Reading native EXR compatibility output', 0)
        image.save_render(str(path), scene=bpy.context.scene)
        loaded = bpy.data.images.load(str(path), check_existing=False)
        if len(loaded.pixels) != pixels.size:
            raise RuntimeError('Incomplete OptiX EXR output')
        loaded.pixels.foreach_get(pixels)
        return pixels, 'exr'
    finally:
        if loaded is not None:
            bpy.data.images.remove(loaded)
        path.unlink(missing_ok=True)
