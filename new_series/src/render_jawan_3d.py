import json
import math
import os
import random
import subprocess
import sys
import numpy as np
import moderngl
from pyrr import Matrix44, Vector3
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
# Render 3D scene at crisp 720x1280 then upscale smoothly (fast & super anti-aliased feel on llvmpipe!)
RW, RH = 720, 1280
ROOT = "/home/antigravity/reel-bot"
FONTS_DIR = os.path.join(ROOT, "assets/fonts")

# 2D UI colors
INK = (10, 14, 20)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (250, 204, 21)
AMBER = (245, 158, 11)
ORANGE_RED = (255, 86, 48)
RED = (220, 38, 38)
GREEN_LIGHT = (132, 152, 92)
CYAN_HOLO = (56, 224, 255)
SAFFRON = (255, 153, 51)
SIGN_GREEN = (20, 104, 54)

_FC = {}


def get_font(kind: str, size: int):
    k = (kind, max(8, int(size)))
    if k not in _FC:
        if kind == "archivo":
            f = ImageFont.truetype(os.path.join(FONTS_DIR, "ArchivoBlack-Regular.ttf"), k[1])
        else:
            f = ImageFont.truetype(os.path.join(FONTS_DIR, "PlusJakartaSans.ttf"), k[1])
            try:
                f.set_variation_by_name("Bold")
            except Exception:
                pass
        _FC[k] = f
    return _FC[k]


def ease_out_back(t: float, dur: float = 0.30) -> float:
    if t <= 0:
        return 0.0
    if t >= dur:
        return 1.0
    x = t / dur
    return 1 + 2.70158 * ((x - 1) ** 3) + 1.70158 * ((x - 1) ** 2)


def ease_out_cubic(t: float, dur: float = 0.45) -> float:
    x = max(0.0, min(1.0, t / max(0.01, dur)))
    return 1.0 - (1.0 - x) ** 3


# ==================== 3D GEOMETRY BUILDERS ====================
def build_box():
    """Unit cube centered at origin with crisp flat face normals."""
    faces = [
        ([(-0.5, -0.5, 0.5), (0.5, -0.5, 0.5), (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5)], (0, 0, 1)),
        ([(0.5, -0.5, -0.5), (-0.5, -0.5, -0.5), (-0.5, 0.5, -0.5), (0.5, 0.5, -0.5)], (0, 0, -1)),
        ([(-0.5, 0.5, 0.5), (0.5, 0.5, 0.5), (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5)], (0, 1, 0)),
        ([(-0.5, -0.5, -0.5), (0.5, -0.5, -0.5), (0.5, -0.5, 0.5), (-0.5, -0.5, 0.5)], (0, -1, 0)),
        ([(0.5, -0.5, 0.5), (0.5, -0.5, -0.5), (0.5, 0.5, -0.5), (0.5, 0.5, 0.5)], (1, 0, 0)),
        ([(-0.5, -0.5, -0.5), (-0.5, -0.5, 0.5), (-0.5, 0.5, 0.5), (-0.5, 0.5, -0.5)], (-1, 0, 0)),
    ]
    verts = []
    for qs, n in faces:
        for i in (0, 1, 2, 0, 2, 3):
            verts.extend((*qs[i], *n))
    return np.array(verts, dtype=np.float32)


def build_sphere(stacks=12, slices=18):
    verts = []
    for i in range(stacks):
        p0 = math.pi * (-0.5 + i / stacks)
        p1 = math.pi * (-0.5 + (i + 1) / stacks)
        for j in range(slices):
            t0 = 2 * math.pi * j / slices
            t1 = 2 * math.pi * (j + 1) / slices
            pts = []
            for p, t in ((p0, t0), (p0, t1), (p1, t1), (p1, t0)):
                x = math.cos(p) * math.cos(t)
                y = math.sin(p)
                z = math.cos(p) * math.sin(t)
                pts.append((x * 0.5, y * 0.5, z * 0.5, x, y, z))
            for idx in (0, 1, 2, 0, 2, 3):
                verts.extend(pts[idx])
    return np.array(verts, dtype=np.float32)


def build_cylinder(slices=16):
    verts = []
    for j in range(slices):
        a0 = 2 * math.pi * j / slices
        a1 = 2 * math.pi * (j + 1) / slices
        x0, z0 = math.cos(a0), math.sin(a0)
        x1, z1 = math.cos(a1), math.sin(a1)
        # Side
        p = [(x0 * 0.5, -0.5, z0 * 0.5, x0, 0, z0),
             (x1 * 0.5, -0.5, z1 * 0.5, x1, 0, z1),
             (x1 * 0.5, 0.5, z1 * 0.5, x1, 0, z1),
             (x0 * 0.5, 0.5, z0 * 0.5, x0, 0, z0)]
        for i in (0, 1, 2, 0, 2, 3):
            verts.extend(p[i])
        # Top & bottom caps
        verts.extend((0, 0.5, 0, 0, 1, 0, x0 * 0.5, 0.5, z0 * 0.5, 0, 1, 0, x1 * 0.5, 0.5, z1 * 0.5, 0, 1, 0))
        verts.extend((0, -0.5, 0, 0, -1, 0, x1 * 0.5, -0.5, z1 * 0.5, 0, -1, 0, x0 * 0.5, -0.5, z0 * 0.5, 0, -1, 0))
    return np.array(verts, dtype=np.float32)


def build_cone(slices=14):
    verts = []
    for j in range(slices):
        a0 = 2 * math.pi * j / slices
        a1 = 2 * math.pi * (j + 1) / slices
        x0, z0 = math.cos(a0), math.sin(a0)
        x1, z1 = math.cos(a1), math.sin(a1)
        nx, nz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
        nl = math.sqrt(nx * nx + nz * nz + 0.25)
        n = (nx / nl, 0.5 / nl, nz / nl)
        verts.extend((x0 * 0.5, -0.5, z0 * 0.5, *n, x1 * 0.5, -0.5, z1 * 0.5, *n, 0, 0.5, 0, *n))
        verts.extend((0, -0.5, 0, 0, -1, 0, x1 * 0.5, -0.5, z1 * 0.5, 0, -1, 0, x0 * 0.5, -0.5, z0 * 0.5, 0, -1, 0))
    return np.array(verts, dtype=np.float32)


def mat_trs(pos, rot=(0.0, 0.0, 0.0), scl=(1.0, 1.0, 1.0)):
    # pyrr Matrix44 is row-major (column-vector OpenGL uses transpose when sent via .tobytes() with GL_FALSE)
    # Build standard column-vector matrix order: T @ R @ S, and upload transposed via .T.astype('f4')
    m = Matrix44.identity(dtype="f4")
    if scl != (1.0, 1.0, 1.0):
        m = Matrix44.from_scale(scl, dtype="f4") @ m
    if rot[2] != 0.0:
        m = m @ Matrix44.from_z_rotation(rot[2], dtype="f4")
    if rot[0] != 0.0:
        m = m @ Matrix44.from_x_rotation(rot[0], dtype="f4")
    if rot[1] != 0.0:
        m = m @ Matrix44.from_y_rotation(rot[1], dtype="f4")
    m = m @ Matrix44.from_translation(pos, dtype="f4")
    return m


# ==================== GLSL SHADERS ====================
VERT_3D = """
#version 330 core
in vec3 in_pos;
in vec3 in_norm;
uniform mat4 u_mvp;
uniform mat4 u_model;
out vec3 v_wpos;
out vec3 v_wnorm;
void main() {
    vec4 wp = u_model * vec4(in_pos, 1.0);
    v_wpos = wp.xyz;
    v_wnorm = normalize(mat3(u_model) * in_norm);
    gl_Position = u_mvp * vec4(in_pos, 1.0);
}
"""

FRAG_3D = """
#version 330 core
in vec3 v_wpos;
in vec3 v_wnorm;
uniform vec3 u_color;
uniform vec3 u_sun_dir;
uniform vec3 u_sun_col;
uniform vec3 u_amb_col;
uniform vec3 u_cam_pos;
uniform vec3 u_fog_col;
uniform float u_fog_near;
uniform float u_fog_far;
uniform float u_emissive;
uniform float u_spec;
uniform float u_alpha;
out vec4 fragColor;
void main() {
    vec3 N = normalize(v_wnorm);
    vec3 L = normalize(u_sun_dir);
    vec3 V = normalize(u_cam_pos - v_wpos);
    float diff = max(dot(N, L), 0.0);
    // Warm-cool toy-style hemisphere wrap lighting + soft front fill so subjects never turn muddy
    float hemi = 0.5 + 0.5 * N.y;
    float fill = max(dot(N, normalize(vec3(-0.35, 0.55, 0.78))), 0.0) * 0.48;
    vec3 ambient = u_amb_col * (0.78 + 0.36 * hemi);
    // Crisp Blinn-Phong specular highlight
    vec3 H = normalize(L + V);
    float sp = pow(max(dot(N, H), 0.0), 28.0) * u_spec;
    // Cinematic sunset rim light
    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0) * 0.46;
    vec3 lit = u_color * (ambient + u_sun_col * diff * 0.92 + vec3(1.0, 0.88, 0.74) * fill) + u_sun_col * sp + u_sun_col * rim * 0.48;
    vec3 col = mix(lit, u_color * 1.45, u_emissive);
    float dist = length(u_cam_pos - v_wpos);
    float fog = clamp((dist - u_fog_near) / max(1.0, u_fog_far - u_fog_near), 0.0, 1.0);
    fog = fog * fog;
    col = mix(col, u_fog_col, fog * (1.0 - u_emissive * 0.72));
    fragColor = vec4(col, u_alpha);
}
"""

VERT_SKY = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.999, 1.0);
}
"""

FRAG_SKY = """
#version 330 core
in vec2 v_uv;
uniform vec3 u_top;
uniform vec3 u_mid;
uniform vec3 u_hor;
uniform vec2 u_sun_uv;
uniform float u_sun_pow;
out vec4 fragColor;
void main() {
    float y = v_uv.y;
    vec3 col = y > 0.56 ? mix(u_mid, u_top, (y - 0.56) / 0.44)
                        : mix(u_hor, u_mid, clamp((y - 0.34) / 0.22, 0.0, 1.0));
    float d = length((v_uv - u_sun_uv) * vec2(0.65, 1.0));
    float glow = exp(-d * 4.5) * u_sun_pow;
    float disc = smoothstep(0.11, 0.085, d) * u_sun_pow;
    col += vec3(1.0, 0.72, 0.38) * glow * 0.65 + vec3(1.0, 0.93, 0.78) * disc * 0.85;
    fragColor = vec4(col, 1.0);
}
"""


class Engine3D:
    def __init__(self, rw=RW, rh=RH):
        self.rw, self.rh = rw, rh
        self.ctx = moderngl.create_standalone_context()
        self.fbo = self.ctx.simple_framebuffer((rw, rh), components=4)
        self.fbo.use()
        self.prog = self.ctx.program(vertex_shader=VERT_3D, fragment_shader=FRAG_3D)
        self.sky_prog = self.ctx.program(vertex_shader=VERT_SKY, fragment_shader=FRAG_SKY)

        self.vaos = {}
        for name, data in [("box", build_box()), ("sphere", build_sphere()),
                           ("cyl", build_cylinder()), ("cone", build_cone())]:
            vbo = self.ctx.buffer(data.tobytes())
            self.vaos[name] = self.ctx.simple_vertex_array(self.prog, vbo, "in_pos", "in_norm")

        sky_q = np.array([-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1], dtype=np.float32)
        self.sky_vao = self.ctx.simple_vertex_array(self.sky_prog, self.ctx.buffer(sky_q.tobytes()), "in_pos")
        self.vp = None
        self.cam_pos = Vector3([0, 3, 10])

    def begin(self, cam_pos, target, fov, sky_top, sky_mid, sky_hor, sun_dir, sun_col, amb_col,
              fog_col, fog_near=14.0, fog_far=85.0, sun_uv=(0.5, 0.50), sun_pow=1.0):
        self.fbo.use()
        self.ctx.viewport = (0, 0, self.rw, self.rh)
        self.ctx.clear(sky_hor[0], sky_hor[1], sky_hor[2], 1.0)
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.BLEND)
        self.sky_prog["u_top"].value = sky_top
        self.sky_prog["u_mid"].value = sky_mid
        self.sky_prog["u_hor"].value = sky_hor
        self.sky_prog["u_sun_uv"].value = sun_uv
        self.sky_prog["u_sun_pow"].value = sun_pow
        self.sky_vao.render()

        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA

        self.cam_pos = Vector3(cam_pos, dtype="f4")
        proj = Matrix44.perspective_projection(fov, self.rw / self.rh, 0.2, 220.0, dtype="f4")
        view = Matrix44.look_at(self.cam_pos, Vector3(target, dtype="f4"), Vector3([0, 1, 0], dtype="f4"), dtype="f4")
        self.vp = view @ proj
        self.prog["u_sun_dir"].value = tuple(sun_dir)
        self.prog["u_sun_col"].value = tuple(sun_col)
        self.prog["u_amb_col"].value = tuple(amb_col)
        self.prog["u_cam_pos"].value = tuple(self.cam_pos)
        self.prog["u_fog_col"].value = tuple(fog_col)
        self.prog["u_fog_near"].value = float(fog_near)
        self.prog["u_fog_far"].value = float(fog_far)

    def draw(self, prim: str, pos, color, scl=(1, 1, 1), rot=(0, 0, 0), emissive=0.0, spec=0.28, alpha=1.0):
        m = mat_trs(pos, rot, scl)
        mvp = m @ self.vp
        # pyrr Matrix44 .tobytes() is already OpenGL column-major contiguous layout for v @ M = M^T @ v!
        self.prog["u_model"].write(m.astype("f4").tobytes())
        self.prog["u_mvp"].write(mvp.astype("f4").tobytes())
        self.prog["u_color"].value = tuple(color)
        self.prog["u_emissive"].value = float(emissive)
        self.prog["u_spec"].value = float(spec)
        self.prog["u_alpha"].value = float(alpha)
        self.vaos[prim].render()

    def project(self, world_pos):
        """Project 3D world point -> 2D pixel coords on 1080x1920 overlay (or None if behind camera)."""
        p = np.array([world_pos[0], world_pos[1], world_pos[2], 1.0], dtype=np.float32)
        c = p @ np.array(self.vp, dtype=np.float32)
        if c[3] <= 0.1:
            return None
        ndc_x, ndc_y = c[0] / c[3], c[1] / c[3]
        return (int((ndc_x * 0.5 + 0.5) * W), int((1.0 - (ndc_y * 0.5 + 0.5)) * H))

    def to_image(self) -> Image.Image:
        raw = self.fbo.read(components=3)
        im = Image.frombytes("RGB", (self.rw, self.rh), raw).transpose(Image.FLIP_TOP_BOTTOM)
        return im.resize((W, H), Image.BILINEAR)


# ==================== 3D ASSET DRAWERS ====================
def draw_bridge_3d(e: Engine3D, t: float, show_gantry=False, show_flag=True):
    # Sea water plane
    e.draw("box", (0, -2.2, -55), (0.09, 0.15, 0.25), scl=(180, 0.4, 210), spec=0.65)
    # Shimmering sunset reflection band on sea
    e.draw("box", (0, -1.96, -65), (0.95, 0.62, 0.34), scl=(9.5, 0.05, 130), emissive=0.55, alpha=0.35)
    # Main asphalt bridge deck
    e.draw("box", (0, -0.25, -45), (0.18, 0.20, 0.23), scl=(15.5, 0.5, 140), spec=0.18)
    # Concrete side barriers
    for sx in (-7.9, 7.9):
        e.draw("box", (sx, 0.48, -45), (0.50, 0.52, 0.56), scl=(0.65, 1.0, 140), spec=0.12)
    # Double yellow center lines
    for lx in (-0.22, 0.22):
        e.draw("box", (lx, 0.015, -45), (0.98, 0.80, 0.12), scl=(0.16, 0.02, 138), emissive=0.28)
    # Dashed white lane lines
    for z in range(12, -102, -7):
        for lx in (-3.9, 3.9):
            e.draw("box", (lx, 0.015, z), (0.90, 0.91, 0.94), scl=(0.16, 0.02, 3.2))

    # Streetlamps along both barriers
    for z in range(4, -76, -14):
        for side in (-1, 1):
            px = side * 7.85
            e.draw("cyl", (px, 2.5, z), (0.20, 0.22, 0.26), scl=(0.16, 4.4, 0.16))
            e.draw("sphere", (px - side * 0.45, 4.75, z), (1.0, 0.88, 0.58), scl=(0.48, 0.36, 0.48), emissive=0.95)

    # Iconic Bandra-Worli Sea Link Twin A-frame Pylons & golden cables!
    for pz in (-38, -74):
        for side in (-1, 1):
            e.draw("box", (side * 6.8, 12.5, pz), (0.34, 0.35, 0.40),
                   scl=(1.6, 26.0, 2.1), rot=(0, 0, side * 0.16))
            # Fanning steel suspension cables
            for ci in range(7):
                frac = ci / 6.0
                cx = side * (6.8 + 4.8 * frac)
                cz = pz + (ci - 3) * 3.8
                e.draw("cyl", (side * (4.4 + frac * 1.8), 11.2 - frac * 2.2, cz * 0.5 + pz * 0.5),
                       (0.92, 0.78, 0.56), scl=(0.06, 22.0, 0.06),
                       rot=(0.35 if ci > 3 else -0.35, 0, -side * (0.25 + frac * 0.14)), emissive=0.22)
        for by in (10.5, 17.5):
            bw = 10.6 if by < 14 else 8.4
            e.draw("box", (0, by, pz), (0.36, 0.37, 0.42), scl=(bw, 1.25, 1.5))

    # Distant Mumbai skyline silhouettes
    sky_b = [(-22, 9, -98, 6), (-14, 14, -104, 5), (-30, 7, -96, 6),
             (15, 13, -102, 5.5), (23, 10, -96, 6), (31, 16, -106, 6)]
    for bx, bh, bz, bw in sky_b:
        e.draw("box", (bx, bh * 0.5 - 2.0, bz), (0.14, 0.15, 0.22), scl=(bw, bh, 5))

    # Waving 3D Indian Flag on pole left (clearly framed in sky!)
    if show_flag:
        fx0, fz0 = -3.3, -2.5
        e.draw("cyl", (fx0, 2.7, fz0), (0.72, 0.76, 0.80), scl=(0.12, 5.4, 0.12), spec=0.6)
        e.draw("sphere", (fx0, 5.48, fz0), (0.98, 0.80, 0.20), scl=(0.28, 0.28, 0.28), emissive=0.45)
        for si in range(6):
            p = si / 5.0
            wz = fz0 + math.sin(t * 5.2 - p * 4.2) * 0.24 * p
            fx = fx0 + 0.34 + p * 1.9
            e.draw("box", (fx, 5.02, wz), (1.0, 0.60, 0.20), scl=(0.44, 0.42, 0.07), emissive=0.22)
            e.draw("box", (fx, 4.60, wz), (0.98, 0.98, 0.98), scl=(0.44, 0.42, 0.07), emissive=0.22)
            e.draw("box", (fx, 4.18, wz), (0.07, 0.53, 0.03), scl=(0.44, 0.42, 0.07), emissive=0.22)

    # Overhead green highway gantry sign for reverse-angle MUMBAI shot
    if show_gantry:
        for sx in (-6.8, 6.8):
            e.draw("cyl", (sx, 3.8, -14), (0.60, 0.64, 0.68), scl=(0.35, 8.0, 0.35))
        e.draw("box", (0, 6.6, -14), (0.08, 0.42, 0.22), scl=(13.2, 2.5, 0.38))


def draw_car_3d(e: Engine3D, pos, col, yaw=0.0):
    px, py, pz = pos
    e.draw("box", (px, py + 0.55, pz), col, scl=(2.0, 0.78, 4.1), rot=(0, yaw, 0), spec=0.55)
    e.draw("box", (px, py + 1.15, pz - 0.15), col, scl=(1.68, 0.62, 2.1), rot=(0, yaw, 0), spec=0.55)
    e.draw("box", (px, py + 1.14, pz + 0.1), (0.18, 0.24, 0.34), scl=(1.74, 0.48, 1.85), rot=(0, yaw, 0), spec=0.8)
    for wx in (-0.98, 0.98):
        for wz in (-1.25, 1.25):
            e.draw("cyl", (px + wx, py + 0.30, pz + wz), (0.08, 0.08, 0.10), scl=(0.58, 0.32, 0.58), rot=(0, yaw, math.pi * 0.5))
    # Glowing amber hazard lights
    for hx in (-0.68, 0.68):
        e.draw("sphere", (px + hx, py + 0.62, pz + 2.02), (1.0, 0.78, 0.22), scl=(0.28, 0.22, 0.18), emissive=0.95)


def draw_barricade_3d(e: Engine3D, pos):
    px, py, pz = pos
    e.draw("box", (px, py + 0.45, pz), (0.62, 0.64, 0.68), scl=(2.2, 0.9, 0.6))
    e.draw("box", (px, py + 0.78, pz + 0.04), (0.96, 0.62, 0.08), scl=(2.22, 0.22, 0.62), emissive=0.22)


def draw_soldier_3d(e: Engine3D, pos, scale=1.0, yaw=0.0, t=0.0, smile=False, holo=False, alpha=1.0):
    px, py, pz = pos
    s = scale
    bob = abs(math.sin(t * 2.8 + px)) * 0.06 * s
    c_uni = (0.22, 0.88, 1.0) if holo else (0.36, 0.44, 0.24)
    c_dk = (0.14, 0.68, 0.86) if holo else (0.24, 0.29, 0.16)
    c_skin = (0.30, 0.92, 1.0) if holo else (0.86, 0.66, 0.50)
    em = 0.85 if holo else 0.0
    a = alpha
    # Shadow disc
    if not holo:
        e.draw("cyl", (px, py + 0.02, pz), (0.04, 0.04, 0.06), scl=(1.05 * s, 0.02, 1.05 * s), alpha=0.45)
    # Boots & legs
    for sx in (-0.22, 0.22):
        e.draw("box", (px + sx * s, py + 0.12 * s, pz), (0.12, 0.13, 0.15) if not holo else c_dk,
               scl=(0.24 * s, 0.22 * s, 0.34 * s), emissive=em, alpha=a)
        e.draw("cyl", (px + sx * s, py + (0.60 + bob) * s, pz), c_dk, scl=(0.22 * s, 0.84 * s, 0.22 * s), emissive=em, alpha=a)
    # Torso & tactical vest
    e.draw("box", (px, py + (1.42 + bob) * s, pz), c_uni, scl=(0.76 * s, 0.90 * s, 0.46 * s), rot=(0, yaw, 0), emissive=em, alpha=a)
    e.draw("box", (px, py + (1.44 + bob) * s, pz), c_dk, scl=(0.64 * s, 0.68 * s, 0.52 * s), rot=(0, yaw, 0), emissive=em, alpha=a)
    # Backpack on back (opposite facing direction)
    bz_off = 0.34 * s * math.cos(yaw)
    bx_off = 0.34 * s * math.sin(yaw)
    e.draw("box", (px + bx_off, py + (1.46 + bob) * s, pz + bz_off), c_dk, scl=(0.54 * s, 0.64 * s, 0.26 * s), rot=(0, yaw, 0), emissive=em, alpha=a)
    # Tricolor patch on backpack & chest (only solid hero)
    if not holo:
        for pi, pc in enumerate(((1.0, 0.60, 0.20), (0.98, 0.98, 0.98), (0.07, 0.53, 0.03))):
            e.draw("box", (px + bx_off * 1.4, py + (1.62 - pi * 0.055 + bob) * s, pz + bz_off * 1.42),
                   pc, scl=(0.24 * s, 0.055 * s, 0.04 * s), rot=(0, yaw, 0), emissive=0.25)
    # Arms
    for sx in (-0.49, 0.49):
        e.draw("cyl", (px + sx * s, py + (1.36 + bob) * s, pz), c_uni, scl=(0.19 * s, 0.72 * s, 0.19 * s), emissive=em, alpha=a)
    # Rifle held diagonally
    e.draw("box", (px + 0.18 * s, py + (1.34 + bob) * s, pz - 0.32 * s), (0.14, 0.16, 0.20) if not holo else c_dk,
           scl=(0.10 * s, 0.12 * s, 1.35 * s), rot=(0.28, yaw + 0.45, 0), emissive=em, alpha=a)
    # Head & steel helmet
    hy = py + (2.18 + bob) * s
    e.draw("sphere", (px, hy, pz), c_skin, scl=(0.68 * s, 0.68 * s, 0.68 * s), emissive=em, spec=0.2, alpha=a)
    e.draw("sphere", (px, hy + 0.14 * s, pz), c_uni, scl=(0.76 * s, 0.54 * s, 0.76 * s), emissive=em, spec=0.38, alpha=a)
    # Eyes when facing camera
    if not holo and abs(math.sin(yaw)) < 0.8 and math.cos(yaw) > 0.3:
        for ex in (-0.13, 0.13):
            e.draw("sphere", (px + ex * s, hy - 0.02 * s, pz + 0.31 * s), (0.08, 0.08, 0.10), scl=(0.10 * s, 0.10 * s, 0.08 * s))
        # Confident smile indicator
        if smile:
            e.draw("box", (px, hy - 0.16 * s, pz + 0.30 * s), (0.12, 0.06, 0.05), scl=(0.22 * s, 0.05 * s, 0.04 * s))


def draw_general_kaal_3d(e: Engine3D, pos, scale=1.0, t=0.0, laughing=False, eye_flare=1.0, cross_n=3):
    px, py, pz = pos
    s = scale
    bob = math.sin(t * (13.0 if laughing else 2.2)) * (0.18 if laughing else 0.06) * s
    # Giant dark armored trenchcoat body
    e.draw("cyl", (px, py + (0.02) * s, pz), (0.04, 0.04, 0.06), scl=(2.9 * s, 0.02, 2.5 * s), alpha=0.52)
    e.draw("box", (px, py + (2.35 + bob) * s, pz), (0.10, 0.11, 0.14), scl=(2.5 * s, 4.6 * s, 1.5 * s), spec=0.25)
    # Brass epaulettes
    for side in (-1, 1):
        e.draw("box", (px + side * 1.48 * s, py + (4.55 + bob) * s, pz), (0.96, 0.68, 0.14), scl=(0.68 * s, 0.36 * s, 0.9 * s), spec=0.7)
    # Crossed-out city highway boards on chest!
    for ci in range(3):
        by = py + (3.65 - ci * 0.85 + bob) * s
        e.draw("box", (px, by, pz + 0.86 * s), (0.08, 0.42, 0.22), scl=(2.1 * s, 0.56 * s, 0.14 * s), emissive=0.14)
        if ci < cross_n:
            e.draw("box", (px, by, pz + 0.96 * s), (0.92, 0.14, 0.14), scl=(2.0 * s, 0.12 * s, 0.06 * s),
                   rot=(0, 0, 0.18), emissive=0.45)
    # Giant STOP sign staff
    e.draw("cyl", (px - 1.95 * s, py + 3.4 * s, pz + 0.2 * s), (0.72, 0.76, 0.80), scl=(0.14 * s, 6.8 * s, 0.14 * s), spec=0.7)
    e.draw("cyl", (px - 1.95 * s, py + 6.7 * s, pz + 0.2 * s), (0.88, 0.12, 0.12),
           scl=(1.45 * s, 0.18 * s, 1.45 * s), rot=(math.pi * 0.5, 0, 0), emissive=0.28)
    # Skull Head & chattering jaw
    hy = py + (5.55 + bob) * s
    jaw_drop = abs(math.sin(t * 18.0)) * 0.38 * s if laughing else 0.0
    e.draw("sphere", (px, hy, pz), (0.92, 0.90, 0.84), scl=(1.55 * s, 1.45 * s, 1.45 * s), spec=0.35)
    e.draw("box", (px, hy - 0.68 * s - jaw_drop, pz + 0.28 * s), (0.88, 0.86, 0.80), scl=(0.95 * s, 0.42 * s, 0.82 * s))
    if laughing:
        e.draw("box", (px, hy - 0.42 * s - jaw_drop * 0.4, pz + 0.42 * s), (0.10, 0.02, 0.03), scl=(0.76 * s, 0.38 * s, 0.52 * s))
    # Glowing red-orange emissive eyes!
    fl = (1.0 + 0.28 * math.sin(t * 9.0)) * eye_flare
    for side in (-1, 1):
        e.draw("sphere", (px + side * 0.34 * s, hy + 0.08 * s, pz + 0.64 * s), (0.08, 0.02, 0.02), scl=(0.34 * s, 0.30 * s, 0.22 * s))
        e.draw("sphere", (px + side * 0.34 * s, hy + 0.08 * s, pz + 0.72 * s),
               (1.0, 0.36, 0.12), scl=(0.24 * s * fl, 0.22 * s * fl, 0.18 * s), emissive=1.0)
    # Officer cap
    e.draw("cyl", (px, hy + 0.72 * s, pz), (0.10, 0.11, 0.14), scl=(1.85 * s, 0.46 * s, 1.85 * s))
    e.draw("box", (px, hy + 0.50 * s, pz + 0.42 * s), (0.96, 0.72, 0.14), scl=(1.55 * s, 0.10 * s, 0.9 * s), spec=0.8)


def draw_tank_3d(e: Engine3D, pos, scale=1.0, yaw=0.0):
    px, py, pz = pos
    s = scale
    e.draw("cyl", (px, py + 0.03, pz), (0.04, 0.04, 0.05), scl=(3.8 * s, 0.02, 4.6 * s), alpha=0.5)
    e.draw("box", (px, py + 0.65 * s, pz), (0.34, 0.40, 0.22), scl=(2.9 * s, 0.95 * s, 4.2 * s), rot=(0, yaw, 0), spec=0.35)
    for tx in (-1.35, 1.35):
        e.draw("box", (px + tx * s, py + 0.42 * s, pz), (0.14, 0.15, 0.16), scl=(0.65 * s, 0.72 * s, 4.35 * s), rot=(0, yaw, 0))
    e.draw("box", (px, py + 1.38 * s, pz), (0.38, 0.44, 0.24), scl=(1.85 * s, 0.76 * s, 2.0 * s), rot=(0, yaw, 0), spec=0.4)
    # Main gun barrel pointing toward zombies (-Z)
    e.draw("cyl", (px, py + 1.44 * s, pz - 2.0 * s), (0.28, 0.32, 0.20),
           scl=(0.24 * s, 2.8 * s, 0.24 * s), rot=(math.pi * 0.5, yaw, 0), spec=0.5)


def draw_heli_3d(e: Engine3D, pos, t=0.0, scale=1.0):
    px, py, pz = pos
    s = scale
    e.draw("sphere", (px, py, pz), (0.34, 0.40, 0.24), scl=(1.7 * s, 1.2 * s, 3.0 * s), spec=0.45)
    e.draw("box", (px, py + 0.18 * s, pz + 2.2 * s), (0.28, 0.34, 0.20), scl=(0.45 * s, 0.45 * s, 2.8 * s))
    e.draw("box", (px, py + 0.55 * s, pz + 3.4 * s), (0.24, 0.28, 0.18), scl=(0.18 * s, 1.1 * s, 0.65 * s))
    # Cockpit glass
    e.draw("sphere", (px, py + 0.08 * s, pz - 1.1 * s), (0.18, 0.28, 0.38), scl=(1.28 * s, 0.78 * s, 1.15 * s), spec=0.9)
    # Skids
    for sx in (-0.85, 0.85):
        e.draw("cyl", (px + sx * s, py - 0.82 * s, pz), (0.12, 0.13, 0.15), scl=(0.14 * s, 2.6 * s, 0.14 * s), rot=(math.pi * 0.5, 0, 0))
    # Spinning main rotor blades
    ang = t * 28.0
    e.draw("box", (px, py + 0.85 * s, pz), (0.10, 0.10, 0.12), scl=(5.8 * s, 0.08 * s, 0.26 * s), rot=(0, ang, 0))
    e.draw("box", (px, py + 0.85 * s, pz), (0.10, 0.10, 0.12), scl=(0.26 * s, 0.08 * s, 5.8 * s), rot=(0, ang, 0))


def draw_ammo_crate_3d(e: Engine3D, t=0.0):
    # Concrete bridge floor
    e.draw("box", (0, -0.5, 0), (0.22, 0.22, 0.24), scl=(22, 1, 22))
    # Olive crate base & open lid
    e.draw("box", (0, 0.55, 0), (0.34, 0.42, 0.22), scl=(5.4, 1.2, 3.0), spec=0.35)
    e.draw("box", (0, 1.08, 0), (0.12, 0.14, 0.11), scl=(4.9, 0.32, 2.5))
    e.draw("box", (0, 2.1, -1.65), (0.30, 0.38, 0.20), scl=(5.4, 2.5, 0.24), rot=(-0.22, 0, 0))
    # 30 REAL 3D gleaming brass bullets (3 rows x 10)!
    glint = int(t * 7.0) % 30
    idx = 0
    for r in range(3):
        bz = -0.68 + r * 0.68
        for c in range(10):
            bx = -2.02 + c * 0.45
            em = 0.85 if idx == glint or idx == (glint + 13) % 30 else 0.22
            e.draw("cyl", (bx, 1.38, bz), (0.94, 0.74, 0.26), scl=(0.22, 0.62, 0.22), spec=0.95, emissive=em)
            e.draw("cone", (bx, 1.82, bz), (0.82, 0.48, 0.22), scl=(0.20, 0.36, 0.20), spec=0.95, emissive=em)
            idx += 1


# ==================== 2D CRISP HUD & CAPTIONS ====================
def draw_text(d, x, y, txt: str, size: int, fill=WHITE, kind="archivo", anchor="mm",
              stroke_w=0, stroke_fill=BLACK, shadow=False):
    f = get_font(kind, size)
    if shadow:
        off = max(3, int(size * 0.07))
        d.text((x + off, y + off), txt, font=f, fill=(0, 0, 0, 185), anchor=anchor,
               stroke_width=stroke_w, stroke_fill=(0, 0, 0, 185))
    d.text((x, y), txt, font=f, fill=fill, anchor=anchor, stroke_width=stroke_w, stroke_fill=stroke_fill)


def draw_hud_overlay(d, day, total_days, zombies, soldiers, tanks, helis):
    bx0, by0, bx1, by1 = 62, 128, 1018, 274
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=28, fill=(14, 20, 30, 228), outline=(148, 163, 184, 160), width=3)
    d.line([(432, by0 + 26), (432, by1 - 24)], fill=(148, 163, 184, 120), width=3)
    d.rounded_rectangle((416, by0 - 30, 664, by0 + 22), radius=26, fill=RED, outline=WHITE, width=4)
    draw_text(d, 540, by0 - 4, f"DAY {day} / {total_days}", 29, WHITE, kind="archivo")
    draw_text(d, 246, by0 + 48, "ZOMBIES", 24, (203, 213, 225), kind="jakarta")
    draw_text(d, 246, by0 + 98, "1,00,000" if zombies == 100000 else f"{zombies:,}", 52, YELLOW, kind="archivo", stroke_w=4)
    draw_text(d, 725, by0 + 48, "AAPKI SENA", 24, (203, 213, 225), kind="jakarta")
    draw_text(d, 515, by0 + 98, f"J:{soldiers}", 36, ORANGE_RED if soldiers == 0 else YELLOW, kind="archivo", anchor="lm")
    draw_text(d, 680, by0 + 98, f"T:{tanks}", 36, ORANGE_RED if tanks == 0 else YELLOW, kind="archivo", anchor="lm")
    draw_text(d, 845, by0 + 98, f"H:{helis}", 36, ORANGE_RED if helis == 0 else YELLOW, kind="archivo", anchor="lm")


def draw_pop_captions(d, words_timed: list, t: float):
    if not words_timed:
        return
    active_i = len(words_timed) - 1
    for i, w in enumerate(words_timed):
        if w["start"] <= t <= w["end"]:
            active_i = i
            break
        elif t < w["start"]:
            active_i = max(0, i - 1)
            break
    page = words_timed[(active_i // 3) * 3:(active_i // 3) * 3 + 3]
    base_sz = 68
    f0 = get_font("archivo", base_sz)
    space_w = d.textlength(" ", font=f0) * 1.85
    tot_w = sum(d.textlength(it["word"], font=f0) for it in page) + space_w * max(0, len(page) - 1)
    if tot_w > 930:
        base_sz = max(44, int(base_sz * (930 / tot_w)))
        f0 = get_font("archivo", base_sz)
        space_w = d.textlength(" ", font=f0) * 1.85
    widths = [d.textlength(it["word"], font=f0) for it in page]
    x = 540 - (sum(widths) + space_w * max(0, len(page) - 1)) / 2
    for off_i, (it, ww) in enumerate(zip(page, widths)):
        gi = (active_i // 3) * 3 + off_i
        if gi == active_i:
            wt = max(0.0, t - it["start"])
            bp = ease_out_back(wt, 0.13)
            fsz = int(round(base_sz * (1.0 + 0.14 * bp if wt < 0.13 else 1.05)))
            lift = -10 * bp if wt < 0.13 else -4
            draw_text(d, x + ww / 2, 1665 + lift, it["word"], fsz, YELLOW, stroke_w=12, shadow=True)
        else:
            draw_text(d, x + ww / 2, 1665, it["word"], base_sz, WHITE, stroke_w=11, shadow=True)
        x += ww + space_w


# ==================== MAIN RENDER LOOP ====================
def render_3d(script_path, timings_path, out_mp4):
    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)
    with open(timings_path, "r", encoding="utf-8") as f:
        timings = json.load(f)

    e = Engine3D(RW, RH)
    n_frames = timings["n_frames"]
    duration = timings["duration"]
    scenes_meta = timings["scenes"]
    day, total_days = script["day"], script["total_days"]

    # Pre-generate 132 real 3D zombies + 36 drifting cinematic embers/dust motes!
    rng = random.Random(42)
    z_coords = [(rng.uniform(-6.8, 6.8), rng.uniform(-38, -14.0), rng.uniform(0.84, 1.14)) for _ in range(132)]
    embers = [(rng.uniform(-7.5, 7.5), rng.uniform(0.3, 9.5), rng.uniform(-24, 6), rng.uniform(0.05, 0.11), rng.uniform(0.4, 1.1)) for _ in range(36)]

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-i", timings["audio_path"],
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "256k", "-shortest",
        "-movflags", "+faststart",
        out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def draw_horde_3d(t_now, z_shift=0.0):
        for i, (zx, zz, zs) in enumerate(z_coords):
            sh = math.sin(t_now * 4.5 + i) * 0.08
            zz_c = zz + z_shift
            e.draw("cyl", (zx, 0.72 * zs + sh, zz_c), (0.30, 0.36, 0.28), scl=(0.48 * zs, 1.3 * zs, 0.36 * zs))
            e.draw("sphere", (zx, 1.62 * zs + sh, zz_c), (0.48, 0.56, 0.42), scl=(0.48 * zs, 0.48 * zs, 0.48 * zs))
            e.draw("sphere", (zx - 0.09 * zs, 1.66 * zs + sh, zz_c + 0.21 * zs), (0.88, 1.0, 0.76), scl=(0.08, 0.08, 0.06), emissive=0.9)
            e.draw("sphere", (zx + 0.09 * zs, 1.66 * zs + sh, zz_c + 0.21 * zs), (0.88, 1.0, 0.76), scl=(0.08, 0.08, 0.06), emissive=0.9)

    def draw_embers_3d(t_now, col=(1.0, 0.72, 0.34)):
        for i, (ex, ey, ez, er, esp) in enumerate(embers):
            yy = (ey + t_now * esp) % 9.5 + 0.2
            xx = ex + math.sin(t_now * 1.4 + i) * 0.45
            e.draw("sphere", (xx, yy, ez), col, scl=(er, er, er), emissive=1.0, alpha=0.72)

    try:
        for fi in range(n_frames):
            t = fi / FPS
            sc_idx = len(scenes_meta) - 1
            for i, sm in enumerate(scenes_meta):
                if sm["start"] <= t < sm["end"]:
                    sc_idx = i
                    break
            sm = scenes_meta[sc_idx]
            sid = sm["id"]
            st = max(0.0, t - sm["start"])
            sd = max(0.1, sm["end"] - sm["start"])

            # Sky & lighting presets
            sky_sunset = ((0.14, 0.14, 0.28), (0.62, 0.32, 0.28), (0.95, 0.64, 0.36))
            sky_dark = ((0.08, 0.04, 0.10), (0.38, 0.08, 0.12), (0.76, 0.28, 0.18))
            sky_hero = ((0.06, 0.15, 0.28), (0.16, 0.38, 0.56), (0.66, 0.80, 0.90))
            sky_burn = ((0.18, 0.02, 0.03), (0.58, 0.08, 0.08), (0.95, 0.36, 0.14))

            if sid == "hook":
                p = st / sd
                e.begin((math.sin(p * 0.6) * 0.4, 2.55, 7.6 - 1.9 * p), (0, 2.2, -18), 46,
                        *sky_sunset, (0.3, 0.4, -0.8), (1.0, 0.76, 0.46), (0.32, 0.28, 0.36), sky_sunset[2], 18, 86)
                draw_bridge_3d(e, t, show_flag=True)
                draw_horde_3d(t)
                draw_general_kaal_3d(e, (0, 0, -21), scale=1.45, t=t)
                draw_soldier_3d(e, (-0.7, 0, 0.2), scale=1.15, yaw=math.pi, t=t)

            elif sid == "bridge":
                p = st / sd
                e.begin((math.sin(p * 1.4) * 1.2, 3.6, 8.8), (0, 1.4, -14), 50,
                        *sky_sunset, (0.3, 0.4, -0.8), (1.0, 0.74, 0.44), (0.30, 0.28, 0.36), sky_sunset[2], 16, 78)
                draw_bridge_3d(e, t, show_flag=False)
                draw_car_3d(e, (-4.3, 0, -4.5), (0.76, 0.20, 0.18), yaw=0.18)
                draw_car_3d(e, (4.6, 0, -8.2), (0.20, 0.42, 0.72), yaw=-0.22)
                draw_barricade_3d(e, (-2.6, 0, -1.6))
                draw_barricade_3d(e, (2.6, 0, -2.1))
                draw_horde_3d(t, z_shift=p * 2.5)
                draw_soldier_3d(e, (0, 0, 1.6), scale=1.08, yaw=math.pi, t=t)

            elif sid == "hero":
                if st < sd * 0.48:
                    p = st / max(0.1, sd * 0.48)
                    e.begin((0.0, 2.35, 3.55 - 0.55 * p), (0, 2.05, 0.0), 40,
                            *sky_sunset, (0.4, 0.4, 0.7), (1.0, 0.80, 0.52), (0.32, 0.30, 0.38), sky_sunset[2], 14, 70)
                    draw_bridge_3d(e, t, show_flag=False)
                    draw_soldier_3d(e, (0, 0, 0), scale=1.08, yaw=0.0, t=t)
                else:
                    p = (st - sd * 0.48) / max(0.1, sd * 0.52)
                    e.begin((math.sin(p * 1.4) * 1.2, 4.1, 4.9 - 0.6 * p), (0, 1.15, 0), 44,
                            *sky_sunset, (0.5, 0.8, 0.6), (1.0, 0.86, 0.56), (0.34, 0.30, 0.28), (0.26, 0.20, 0.18), 10, 48, sun_pow=0.4)
                    draw_ammo_crate_3d(e, t)

            elif sid == "boss_reveal":
                p = ease_out_cubic(st, sd)
                cross_n = 1 if st >= 1.95 else 0
                if st >= 2.65: cross_n = 2
                if st >= 3.35: cross_n = 3
                sh = math.sin(t * 48) * 0.16 if (1.95 <= st <= 2.15 or 2.65 <= st <= 2.85 or 3.35 <= st <= 3.55) else 0
                e.begin((sh, 1.65 + 2.2 * p, -7.2 - 5.2 * p), (0, 4.4 - 0.6 * p, -21), 46,
                        *sky_dark, (0.3, 0.4, 0.8), (1.0, 0.44, 0.28), (0.26, 0.16, 0.20), sky_dark[2], 14, 72, sun_pow=0.6)
                draw_bridge_3d(e, t, show_flag=False)
                draw_horde_3d(t)
                draw_general_kaal_3d(e, (0, 0, -21), scale=1.45, t=t, cross_n=cross_n)

            elif sid == "stakes":
                e.begin((-2.2, 3.8, -22.5), (0.8, 3.8, -2), 52,
                        *sky_sunset, (0.2, 0.5, 0.8), (1.0, 0.78, 0.48), (0.30, 0.28, 0.36), sky_sunset[2], 14, 80)
                draw_bridge_3d(e, t, show_gantry=True, show_flag=False)
                draw_car_3d(e, (-4.2, 0, -8.5), (0.36, 0.40, 0.48), yaw=0.14)
                draw_car_3d(e, (4.4, 0, -10.2), (0.78, 0.54, 0.18), yaw=-0.16)

            elif sid == "laugh_lead":
                e.begin((0, 3.6, -10.5), (0, 5.2, -21), 42,
                        *sky_dark, (0.2, 0.4, 0.8), (1.0, 0.42, 0.24), (0.26, 0.16, 0.20), sky_dark[2], 14, 70)
                draw_bridge_3d(e, t, show_flag=False)
                draw_horde_3d(t)
                draw_general_kaal_3d(e, (0, 0, -21), scale=1.45, t=t, eye_flare=1.25)

            elif sid == "laugh":
                shx = math.sin(t * 58) * 0.22
                shy = math.cos(t * 44) * 0.14
                e.begin((shx, 7.6 + shy, -13.6), (0, 7.3, -21), 38,
                        *sky_dark, (0.2, 0.3, 0.9), (1.0, 0.36, 0.18), (0.26, 0.14, 0.18), sky_dark[2], 12, 60, sun_pow=0.7)
                draw_bridge_3d(e, t, show_flag=False)
                draw_general_kaal_3d(e, (0, 0, -21), scale=1.45, t=t, laughing=True, eye_flare=1.65)

            elif sid == "twist":
                p = ease_out_cubic(st, sd)
                e.begin((0, 2.38, 4.1 - 1.15 * p), (0, 2.08, 0), 40,
                        *sky_hero, (0.4, 0.5, 0.8), (0.95, 0.92, 0.80), (0.30, 0.42, 0.56), sky_hero[2], 14, 76)
                draw_bridge_3d(e, t, show_flag=False)
                draw_soldier_3d(e, (0, 0, 0), scale=1.08, yaw=0.0, t=t, smile=(st > sd * 0.38))

            elif sid in ("spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                n_sol, n_tnk, n_hel = 0, 0, 0
                shx = 0.0
                if sid == "spawn_share" and st > 0.42:
                    shx = math.sin(t * 52) * 0.28 * max(0.0, 1.0 - (st - 0.42) / 0.35)
                e.begin((shx, 3.6, 10.6), (0, 2.0, -4.0), 48,
                        *sky_hero, (0.4, 0.6, 0.7), (0.95, 0.92, 0.80), (0.30, 0.42, 0.56), sky_hero[2], 18, 86)
                draw_bridge_3d(e, t, show_flag=False)
                draw_horde_3d(t)
                draw_soldier_3d(e, (0, 0, 1.8), scale=1.05, yaw=0.0, t=t, smile=True)

                if sid == "spawn_like":
                    n_sol = 2 if st > 0.38 else 0
                    dy = 4.5 * (1.0 - ease_out_cubic(st - 0.22, 0.42))
                    for sx in (-1.9, 1.9):
                        draw_soldier_3d(e, (sx, dy, 1.2), scale=0.98, yaw=0.0, t=t, smile=True)
                else:
                    n_sol = 12 if (sid != "spawn_follow" or st > 0.45) else 2
                    for sx in (-1.9, 1.9):
                        draw_soldier_3d(e, (sx, 0, 1.2), scale=0.98, yaw=0.0, t=t, smile=True)
                    dy_s = 4.0 * (1.0 - ease_out_cubic(st - 0.18, 0.45)) if sid == "spawn_follow" else 0.0
                    for gx, gz in [(-4.8, -1.2), (-3.2, -1.6), (-1.6, -2.0), (1.6, -2.0), (3.2, -1.6), (4.8, -1.2),
                                   (-3.8, -3.5), (-2.0, -3.8), (2.0, -3.8), (3.8, -3.5)]:
                        draw_soldier_3d(e, (gx, dy_s, gz), scale=0.90, yaw=0.0, t=t)

                if sid in ("spawn_share", "spawn_comment"):
                    n_tnk = 1 if (sid == "spawn_comment" or st > 0.42) else 0
                    dy_t = 6.0 * (1.0 - ease_out_cubic(st - 0.12, 0.34)) if sid == "spawn_share" else 0.0
                    draw_tank_3d(e, (4.3, dy_t, -0.5), scale=0.88, yaw=0.0)

                if sid == "spawn_comment":
                    n_hel = 1 if st > 0.35 else 0
                    hp = ease_out_cubic(st - 0.08, 0.65)
                    draw_heli_3d(e, (-7.2 + 4.8 * hp, 6.2 + math.sin(t * 4.5) * 0.25, -4.5), t=t, scale=1.15)

            elif sid == "montage":
                flash_red = (sd * 0.48 <= st <= sd * 0.66)
                sk = sky_burn if flash_red else sky_sunset
                e.begin((math.sin(t * 6) * 0.3, 3.2, 8.8), (0, 2.0, -14), 50,
                        *sk, (0.3, 0.4, -0.8), (1.0, 0.62, 0.36), (0.32, 0.20, 0.24), sk[2], 14, 78)
                draw_bridge_3d(e, t, show_flag=False)
                draw_horde_3d(t, z_shift=1.8)
                draw_soldier_3d(e, (0, 0, 1.8), scale=1.08, yaw=math.pi, t=t)
                draw_tank_3d(e, (4.3, 0, -0.5), scale=0.88, yaw=0.0)
                draw_heli_3d(e, (-2.8, 6.0 + math.sin(t * 5) * 0.22, -4.5), t=t, scale=1.15)

            elif sid == "cta":
                e.begin((0, 2.55, 7.2), (0, 2.2, -16), 46,
                        *sky_sunset, (0.3, 0.4, -0.8), (1.0, 0.76, 0.46), (0.32, 0.28, 0.36), sky_sunset[2], 18, 86)
                draw_bridge_3d(e, t, show_flag=True)
                draw_horde_3d(t)
                draw_general_kaal_3d(e, (0, 0, -21), scale=1.45, t=t)
                draw_soldier_3d(e, (-0.95, 0, 0.2), scale=1.15, yaw=math.pi, t=t)
                # Glowing translucent cyan 3D hologram soldier right next to Veer!
                gp = 0.55 + 0.35 * math.sin(t * 5.2)
                draw_soldier_3d(e, (1.15, 0, 0.2), scale=1.15, yaw=math.pi, t=t, holo=True, alpha=gp)
                q_pt = e.project((1.15, 3.1 + math.sin(t * 4.5) * 0.14, 0.2))

            # Drifting 3D cinematic embers / atmospheric sunset motes
            draw_embers_3d(t, col=(1.0, 0.45, 0.22) if sid in ("boss_reveal", "laugh", "montage") else (1.0, 0.78, 0.42))

            img = e.to_image()
            d = ImageDraw.Draw(img, "RGBA")

            # Project crisp city board labels onto 3D General Kaal chest plates!
            if sid in ("hook", "boss_reveal", "laugh_lead", "cta"):
                bob_k = math.sin(t * 2.2) * 0.06 * 1.45
                for ci, cname in enumerate(("DELHI", "JAIPUR", "PUNE")):
                    cp = e.project((0, (3.65 - ci * 0.85) * 1.45 + bob_k, -21 + 0.92 * 1.45))
                    if cp and 100 < cp[1] < 1750:
                        fsz = 44 if sid == "boss_reveal" else (30 if sid == "laugh_lead" else 16)
                        draw_text(d, cp[0], cp[1], cname, fsz, WHITE, kind="archivo")

            # Crisp 2D Overlays per scene
            if sid == "hook":
                d.rounded_rectangle((74, 158, 286, 224), radius=33, fill=RED, outline=WHITE, width=5)
                draw_text(d, 180, 191, f"DAY {day}", 38, WHITE)
                draw_text(d, 540, 315, "1 JAWAN", 118, WHITE, stroke_w=13, shadow=True)
                draw_text(d, 540, 425, "vs 1,00,000 ZOMBIES", 64, YELLOW, stroke_w=9, shadow=True)
            elif sid == "hero" and st >= sd * 0.48:
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)
                bsc = ease_out_back(st - sd * 0.48, 0.30)
                bw, bh = int(580 * min(1.05, bsc)), int(84 * min(1.05, bsc))
                d.rounded_rectangle((540 - bw // 2, 415 - bh // 2, 540 + bw // 2, 415 + bh // 2),
                                    radius=42, fill=(16, 22, 32, 240), outline=YELLOW, width=6)
                if bsc > 0.7:
                    draw_text(d, 540, 415, "1 RIFLE • 30 GOLIYAAN", 36, YELLOW)
            elif sid == "stakes":
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)
                gp = e.project((0, 6.6, -13.7))
                if gp:
                    draw_text(d, gp[0], gp[1] - 18, "MUMBAI", 60, WHITE, shadow=True)
                    draw_text(d, gp[0], gp[1] + 34, "NEXT EXIT ▲ 2 KM", 28, YELLOW, kind="jakarta")
            elif sid == "laugh":
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)
                for hx, hy, delay, sz in [(215, 480, 0.05, 112), (860, 560, 0.42, 118), (195, 910, 0.85, 124),
                                          (855, 980, 1.32, 114), (245, 1290, 1.85, 120), (835, 1340, 2.25, 108)]:
                    psc = ease_out_back(st - delay, 0.22)
                    if psc > 0.05:
                        draw_text(d, hx, hy, "HA!", int(sz * min(1.08, psc)), ORANGE_RED, stroke_w=11, shadow=True)
            elif sid == "twist":
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)
                if st > sd * 0.35:
                    tsc = ease_out_back(st - sd * 0.35, 0.30)
                    draw_text(d, 540, 410, "SECRET HATHIYAAR:", int(54 * min(1.05, tsc)), WHITE, stroke_w=9, shadow=True)
                    draw_text(d, 540, 505, "TUM!", int(112 * min(1.05, tsc)), YELLOW, stroke_w=12, shadow=True)
            elif sid in ("spawn_like", "spawn_follow", "spawn_share", "spawn_comment"):
                n_s = 2 if (sid == "spawn_like" and st > 0.38) else (0 if sid == "spawn_like" else (12 if (sid != "spawn_follow" or st > 0.45) else 2))
                n_t = 1 if (sid == "spawn_comment" or (sid == "spawn_share" and st > 0.42)) else 0
                n_h = 1 if (sid == "spawn_comment" and st > 0.35) else 0
                lbl, col = {
                    "spawn_like": ("1 LIKE = +2 JAWAN", RED),
                    "spawn_follow": ("FOLLOW = +10 JAWAN", SAFFRON),
                    "spawn_share": ("SHARE = +1 TANK", YELLOW),
                    "spawn_comment": ("COMMENT = +1 HELICOPTER", CYAN_HOLO),
                }[sid]
                draw_hud_overlay(d, day, total_days, 100000, n_s, n_t, n_h)
                d.rounded_rectangle((170, 355, 910, 445), radius=45, fill=(14, 22, 34, 238), outline=col, width=6)
                draw_text(d, 540, 400, lbl, 42, col)
            elif sid == "montage":
                z_drop = max(42000, int(100000 - 58000 * min(1.0, st / max(0.1, sd * 0.7))))
                draw_hud_overlay(d, day, total_days, z_drop, 12, 1, 1)
                active_d = 1 + int((st / sd) * 7) % 7
                for di in range(1, 8):
                    bx = 162 + (di - 1) * 116
                    d.rounded_rectangle((bx, 340, bx + 92, 420), radius=16,
                                        fill=RED if di == active_d else (32, 42, 58, 225),
                                        outline=YELLOW if di == active_d else WHITE, width=4)
                    draw_text(d, bx + 46, 380, str(di), 40, WHITE)
                # Tracer laser streaks
                if not (sd * 0.48 <= st <= sd * 0.66):
                    for k in range(4):
                        px = 220 + k * 210 + math.sin(t * 22 + k) * 35
                        d.line([(px, 1480), (px + math.sin(k) * 30, 990)], fill=YELLOW, width=5)
                        d.ellipse((px - 18, 980, px + 18, 1016), fill=(255, 160, 40, 195))
            elif sid == "cta":
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)
                draw_text(d, 540, 392, "COMMENT: \"JAI HIND\"", 54, YELLOW, stroke_w=9, shadow=True)
                if q_pt:
                    draw_text(d, q_pt[0], q_pt[1], "?", 110, YELLOW, stroke_w=10, shadow=True)
            else:
                draw_hud_overlay(d, day, total_days, 100000, 0, 0, 0)

            # Top retention progress bar
            d.rectangle((0, 0, W, 14), fill=(0, 0, 0, 145))
            d.rectangle((0, 0, int(W * min(1.0, t / max(0.01, duration))), 14),
                        fill=ORANGE_RED if sid in ("boss_reveal", "laugh") else YELLOW)

            draw_pop_captions(d, sm.get("words", []), t)
            proc.stdin.write(img.tobytes())
            if fi % 180 == 0:
                print(f"3D Rendered {fi}/{n_frames} frames ({t:.1f}s/{duration:.1f}s)...", flush=True)
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with {ret}")
    print(f"DONE REAL 3D! Saved {out_mp4}")


if __name__ == "__main__":
    sp = sys.argv[1] if len(sys.argv) > 1 else "/home/antigravity/reel-bot/new_series/src/script_day1_v2.json"
    tp = sys.argv[2] if len(sys.argv) > 2 else "/home/antigravity/reel-bot/new_series/output/timings_jawan_day1_v2.json"
    op = sys.argv[3] if len(sys.argv) > 3 else "/home/antigravity/reel-bot/new_series/output/reel_jawan_day1_3d.mp4"
    render_3d(sp, tp, op)
