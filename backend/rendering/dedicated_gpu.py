"""Windowless GPU compositor using the captured NADOC shader sources."""

import base64
import os
import numpy as np

VERTEX = """#version 330
out vec2 vUv;
void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);vUv=p;gl_Position=vec4(p*2.-1.,0.,1.);}
"""


def fragment(source):
    return (
        "#version 330\n#define texture2D texture\n#define saturate(a) clamp(a,0.,1.)\n"
        "out vec4 outputColor;\n"
        + source.replace("flat varying", "flat in")
        .replace("varying ", "in ")
        .replace("gl_FragColor", "outputColor")
    )


class DedicatedGPU:
    def __init__(self, shaders, *, allow_software=False):
        import moderngl as gl

        self.gl = gl
        self.ctx = gl.create_context(
            standalone=True,
            backend=os.environ.get("NADOC_RENDER_GL_BACKEND", "egl"),
            require=330,
        )
        self.device = self.ctx.info["GL_RENDERER"]
        if not allow_software and any(
            s in self.device.lower() for s in ("llvmpipe", "softpipe", "software")
        ):
            self.ctx.release()
            raise RuntimeError(f"Hardware compositor required; found {self.device}")
        self.denoise = self.ctx.program(
            vertex_shader=VERTEX, fragment_shader=fragment(shaders["denoise"])
        )
        volume_vertex = (
            "#version 330\nuniform mat4 projectionMatrix,viewMatrix;\n"
            + shaders["volumeVertex"]
            .replace("attribute ", "in ")
            .replace("flat varying", "flat out")
        )
        self.volume = self.ctx.program(
            vertex_shader=volume_vertex,
            fragment_shader=fragment(shaders["volumeFragment"]),
        )
        final = (
            shaders["tone"]
            + shaders["colorspace"]
            + """
uniform sampler2D source;uniform float contrast,saturation;in vec2 vUv;
void main(){vec4 p=texture(source,vUv);p.rgb=ACESFilmicToneMapping(p.rgb);
p=sRGBTransferOETF(p);float l=dot(p.rgb,vec3(.2126,.7152,.0722));
p.rgb=clamp((mix(vec3(l),p.rgb,saturation)-.5)*contrast+.5,0.,1.);gl_FragColor=p;}
"""
        )
        self.final = self.ctx.program(
            vertex_shader=VERTEX, fragment_shader=fragment(final)
        )
        self.copy = self.ctx.program(
            vertex_shader=VERTEX,
            fragment_shader=fragment(
                "uniform sampler2D source;in vec2 vUv;void main(){gl_FragColor=texture(source,vUv);}"
            ),
        )
        self.quads = {
            p: self.ctx.vertex_array(p, [])
            for p in (self.denoise, self.final, self.copy)
        }
        self.fields = {}
        self.field_bytes = 0

    def _uniforms(self, program, **values):
        for name, value in values.items():
            if name in program:
                if isinstance(value, np.ndarray):
                    program[name].write(np.asarray(value, dtype="f4").T.tobytes())
                else:
                    program[name].value = value

    def _field(self, cells, read):
        key = tuple(sorted(cells.items()))
        if key in self.fields:
            return self.fields[key]
        # Frame fields may change; never retain a whole trajectory on the GPU.
        data_by_name = {name: read(path) for name, path in cells.items()}
        size = sum(len(data) for data in data_by_name.values())
        if size > 256 * 1024**2:
            raise ValueError("EM field exceeds the 256 MiB GPU buffer limit")
        while self.fields and (
            len(self.fields) >= 2 or self.field_bytes + size > 128 * 1024**2
        ):
            _, old = self.fields.popitem()
            self.field_bytes -= old[3]
            for resource in old[1]:
                resource.release()
        resources = []
        content = []
        corner = self.ctx.buffer(
            np.array([0, 1, 2, 0, 3, 1, 0, 2, 3, 1, 3, 2], dtype="f4").tobytes()
        )
        resources.append(corner)
        content.append((corner, "1f", "corner"))
        count = 0
        for name, data in data_by_name.items():
            buffer = self.ctx.buffer(data)
            resources.append(buffer)
            stride = 3 if name.startswith("p") else 4
            count = len(data) // (stride * 4)
            content.append((buffer, f"{stride}f /i", name))
        vao = self.ctx.vertex_array(self.volume, content)
        resources.append(vao)
        value = (vao, resources, count, size)
        self.fields[key] = value
        self.field_bytes += size
        return value

    def compose(self, pixels, request, post, volumes, read):
        width, height = request["width"], request["height"]
        size = (width, height)
        resources = []

        def texture(data=None, components=4, dtype="f4"):
            item = self.ctx.texture(size, components, data, dtype=dtype)
            item.filter = (self.gl.NEAREST, self.gl.NEAREST)
            item.repeat_x = item.repeat_y = False
            resources.append(item)
            return item

        def target(tex):
            item = self.ctx.framebuffer([tex])
            resources.append(item)
            return item

        def draw(program, fbo, source, **uniforms):
            fbo.use()
            self.ctx.disable(self.gl.BLEND | self.gl.CULL_FACE | self.gl.DEPTH_TEST)
            source.use(0)
            self._uniforms(program, source=0, map=0, **uniforms)
            self.quads[program].render(vertices=3)

        try:
            raw = texture(pixels)
            current = raw
            if post["settings"].get("pathTraceDenoise", True):
                raw.use(1)
                for stride in (1, 2):
                    next_texture = texture()
                    draw(
                        self.denoise,
                        target(next_texture),
                        current,
                        rawMap=1,
                        stride=float(stride),
                    )
                    current = next_texture
            beauty = texture(dtype="f2")
            beauty_target = target(beauty)
            draw(self.copy, beauty_target, current)
            depth = texture(read(post["depth"]), components=1)
            depth.use(0)
            camera = np.asarray(request["camera"]["matrix"]).reshape(4, 4).T
            projection = np.asarray(request["camera"]["projection"]).reshape(4, 4).T
            for cells, spec in zip(post["cells"], volumes, strict=True):
                vao, _, count, _ = self._field(cells, read)
                palette = self.ctx.texture(
                    (256, 1), 4, base64.b64decode(spec["palette"]), dtype="f4"
                )
                resources.append(palette)
                palette.filter = (self.gl.LINEAR, self.gl.LINEAR)
                palette.repeat_x = palette.repeat_y = False
                palette.use(1)
                self._uniforms(
                    self.volume,
                    projectionMatrix=projection,
                    viewMatrix=np.linalg.inv(camera),
                    inverseProjection=np.linalg.inv(projection),
                    cameraWorld=camera,
                    viewportSize=size,
                    sceneDepth=0,
                    palette=1,
                    cutoff=spec["minimum"],
                    colorLow=spec["colorLow"],
                    colorHigh=spec["colorHigh"],
                    weight=spec["weight"],
                )
                # Match the half-float additive integration target used by the browser.
                emission = texture(dtype="f2")
                emission_target = target(emission)
                emission_target.use()
                emission_target.clear()
                self.ctx.enable(self.gl.BLEND | self.gl.CULL_FACE)
                self.ctx.disable(self.gl.DEPTH_TEST)
                self.ctx.cull_face = "front"
                self.ctx.blend_func = (self.gl.ONE, self.gl.ONE)
                vao.render(vertices=12, instances=count)
                beauty_target.use()
                self.ctx.disable(self.gl.CULL_FACE)
                emission.use(0)
                self._uniforms(self.copy, source=0)
                self.quads[self.copy].render(vertices=3)
                depth.use(0)
            result = texture(dtype="f1")
            settings = post["settings"]
            draw(
                self.final,
                target(result),
                beauty,
                toneMappingExposure=float(settings["exposure"]),
                contrast=float(settings["contrast"]),
                saturation=float(settings["saturation"]),
            )
            self.ctx.finish()
            rgba = (
                np.frombuffer(result.read(), np.uint8)
                .reshape(height, width, 4)[::-1]
                .copy()
            )
            # The browser's premultiplied WebGL canvas is read into straight-alpha
            # PNGs. Reproduce that conversion, including transparent RGB clearing.
            alpha = rgba[:, :, 3:4].astype(np.float32)
            straight = np.divide(
                rgba[:, :, :3].astype(np.float32) * 255,
                alpha,
                out=np.zeros((height, width, 3), np.float32),
                where=alpha > 0,
            )
            rgba[:, :, :3] = np.rint(np.clip(straight, 0, 255)).astype(np.uint8)
            return rgba
        finally:
            for item in reversed(resources):
                item.release()

    def close(self):
        for _, resources, _, _ in self.fields.values():
            for item in resources:
                item.release()
        for item in self.quads.values():
            item.release()
        for item in (self.denoise, self.volume, self.final, self.copy):
            item.release()
        self.ctx.release()
