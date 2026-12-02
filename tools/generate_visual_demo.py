'''Build the synthetic Copperline assembly scene and its CPU reference deliveries.'''

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

if __package__:
    from .build_nuke_bundle import ROOT, require_directory_path
    from .generate_usd_demo import _publish
else:
    from build_nuke_bundle import ROOT, require_directory_path
    from generate_usd_demo import _publish


WIDTH, HEIGHT = 768, 432
FRAMES = range(1011, 1019)
MISSING_BEAUTY = 1015
MISSING_UTILITY_CHANNEL = 1016
SETTINGS = '/Render/Settings'
TARGET = (0.0, 1.03, 0.0)
APERTURE = 36.0
FOCAL_LENGTH = 39.0
PRODUCTS = {
    'Beauty': (['R', 'G', 'B'], 'lin_rec709_scene', ('/Render/Vars/C',)),
    'Utility': (['R', 'G', 'B', 'Z'], 'data', ('/Render/Vars/N', '/Render/Vars/Z')),
}


@dataclass(frozen=True)
class Material:
    color: tuple[float, float, float]
    roughness: float
    metallic: float = 0
    emission: float = 0


MATERIALS = {
    'Slate': Material((0.045, 0.073, 0.082), 0.58),
    'Graphite': Material((0.046, 0.065, 0.081), 0.31, 0.60),
    'Titanium': Material((0.19, 0.27, 0.30), 0.29, 0.72),
    'Copper': Material((0.71, 0.25, 0.087), 0.24, 0.67),
    'Ceramic': Material((0.57, 0.69, 0.68), 0.42, 0.12),
    'Enamel': Material((0.019, 0.25, 0.32), 0.24, 0.26),
    'Mint': Material((0.024, 0.56, 0.43), 0.30, 0.13, 0.60),
}


@dataclass(frozen=True)
class Component:
    name: str
    shape: str
    center: tuple[float, float, float]
    size: tuple[float, ...]
    material: str
    axis: int = 1


def _scene(frame):
    phase = (frame - FRAMES.start) / (len(FRAMES) - 1)
    orbital_angle = (phase - 0.5) * 0.48
    eye = (2.35 + 5.9 * math.sin(orbital_angle), 2.72 + phase * 0.22, 5.9 * math.cos(orbital_angle))
    rotor_y = 1.28 + 0.08 * math.sin(phase * math.pi * 2)
    rotor_x = -0.45 + 0.12 * (phase - 0.5)
    parts = [
        Component('DeckLower', 'box', (0, 0.075, 0), (1.80, 0.075, 0.83), 'Graphite'),
        Component('DeckTrim', 'box', (0, 0.156, 0), (1.81, 0.018, 0.84), 'Copper'),
        Component('DeckUpper', 'box', (0, 0.232, 0), (1.72, 0.060, 0.76), 'Titanium'),
        Component('DeckInsert', 'box', (0.34, 0.297, 0), (1.30, 0.014, 0.64), 'Graphite'),
        Component('RotorMount', 'box', (-0.45, 0.36, -0.12), (0.63, 0.068, 0.42), 'Graphite'),
        Component('RotorStand', 'tube', (-0.45, 0.48, -0.11), (0.42, 0, 0.09), 'Titanium'),
        Component('RotorBell', 'tube', (-0.45, 1.28, -0.14), (0.877, 0.73, 0.25), 'Graphite', 2),
        Component('CopperRing', 'tube', (-0.45, 1.28, 0.14), (0.858, 0.735, 0.035), 'Copper', 2),
        Component('CeramicRing', 'tube', (-0.45, 1.28, 0.179), (0.772, 0.735, 0.009), 'Ceramic', 2),
        Component('Rotor', 'sphere', (rotor_x, rotor_y, 0.03), (0.626,), 'Enamel'),
        Component('RotorCollar', 'tube', (rotor_x, rotor_y, 0.628), (0.21, 0, 0.045), 'Graphite', 2),
        Component('RotorRim', 'tube', (rotor_x, rotor_y, 0.674), (0.185, 0.143, 0.015), 'Copper', 2),
        Component('RotorLens', 'sphere', (rotor_x, rotor_y, 0.635), (0.142,), 'Mint'),
        Component('ManifoldStem', 'tube', (1.14, 0.70, -0.04), (0.34, 0, 0.39), 'Graphite'),
        Component('ManifoldCollar', 'tube', (1.14, 0.445, -0.04), (0.40, 0, 0.055), 'Ceramic'),
        Component('ManifoldCap', 'tube', (1.14, 1.131, -0.04), (0.386, 0, 0.060), 'Titanium'),
        Component('ManifoldCrown', 'tube', (1.14, 1.201, -0.04), (0.28, 0, 0.013), 'Copper'),
        Component('ManifoldCore', 'tube', (1.14, 1.217, -0.04), (0.16, 0, 0.018), 'Mint'),
        Component('FeedPipe', 'tube', (0.51, 0.58, -0.06), (0.112, 0, 0.68), 'Copper', 0),
        Component('FeedCoupling', 'tube', (0.76, 0.58, -0.06), (0.157, 0, 0.070), 'Titanium', 0),
        Component('Conduit', 'tube', (1.14, 0.73, 0.32), (0.083, 0, 0.23), 'Copper', 2),
        Component('ConduitEnd', 'tube', (1.14, 0.73, 0.54), (0.109, 0, 0.038), 'Titanium', 2),
    ]
    for index in range(8):
        angle = index * math.tau / 8
        x = -0.45 + 0.818 * math.cos(angle)
        y = 1.28 + 0.818 * math.sin(angle)
        parts.append(Component(f'RingPin{index}', 'tube', (x, y, 0.179), (0.026, 0, 0.015), 'Titanium', 2))
    for index in range(4):
        color = 'Mint' if index == 1 else 'Titanium'
        y = 0.55 + 0.155 * index
        parts.append(Component(f'ManifoldFin{index}', 'tube', (1.14, y, -0.04), (0.375, 0, 0.021), color))
    for index in range(4):
        position = (-0.80 + index * 0.25, 0.236, 0.764)
        parts.append(Component(f'DeckLight{index}', 'box', position, (0.065, 0.011, 0.009), 'Mint'))
    return eye, parts


def _unit(vector, np):
    return vector / np.maximum(np.linalg.norm(vector, axis=-1, keepdims=True), 1e-10)


def _dot(left, right, np):
    return np.sum(left * right, axis=-1)


def _distance(component, origin, direction, inverse, np):
    offset = origin - np.asarray(component.center, dtype=np.float32)
    epsilon = 1e-4
    if component.shape == 'sphere':
        projection = _dot(direction, offset, np)
        discriminant = projection * projection - _dot(offset, offset, np) + component.size[0] ** 2
        root = np.sqrt(np.maximum(discriminant, 0))
        near, far = -projection - root, -projection + root
        return np.where((discriminant >= 0) & (far > epsilon), np.where(near > epsilon, near, far), np.inf)
    if component.shape == 'box':
        half = np.asarray(component.size, dtype=np.float32)
        a, b = (-half - offset) * inverse, (half - offset) * inverse
        near = np.max(np.minimum(a, b), axis=-1)
        far = np.min(np.maximum(a, b), axis=-1)
        return np.where((far >= near) & (far > epsilon), np.where(near > epsilon, near, far), np.inf)

    axis = component.axis
    p, q = (axis + 1) % 3, (axis + 2) % 3
    outer, inner, half = component.size
    axial, axial_ray = offset[..., axis], direction[:, axis]
    radial = direction[:, p] ** 2 + direction[:, q] ** 2
    safe_radial = np.maximum(radial, 1e-12)
    projection = offset[..., p] * direction[:, p] + offset[..., q] * direction[:, q]
    radius_squared = offset[..., p] ** 2 + offset[..., q] ** 2
    nearest = np.full(len(direction), np.inf, dtype=np.float32)
    for radius in (outer, inner) if inner else (outer,):
        discriminant = projection ** 2 - radial * (radius_squared - radius ** 2)
        root = np.sqrt(np.maximum(discriminant, 0))
        for hit in ((-projection - root) / safe_radial, (-projection + root) / safe_radial):
            valid = (discriminant >= 0) & (hit > epsilon) & (np.abs(axial + axial_ray * hit) <= half)
            nearest = np.where(valid & (hit < nearest), hit, nearest)
    for cap in (-half, half):
        hit = (cap - axial) * inverse[:, axis]
        hit_radius = (offset[..., p] + direction[:, p] * hit) ** 2 + (offset[..., q] + direction[:, q] * hit) ** 2
        valid = (hit > epsilon) & (hit_radius >= inner ** 2) & (hit_radius <= outer ** 2)
        nearest = np.where(valid & (hit < nearest), hit, nearest)
    return nearest


def _inverse(direction, np):
    return 1 / np.where(np.abs(direction) < 1e-8, np.copysign(1e-8, direction), direction)


def _normal(component, points, np):
    local = points - np.asarray(component.center, dtype=np.float32)
    if component.shape == 'sphere':
        return _unit(local, np)
    if component.shape == 'box':
        axes = np.argmax(np.abs(local) / np.asarray(component.size, dtype=np.float32), axis=1)
        normals = np.zeros_like(local)
        rows = np.arange(len(local))
        normals[rows, axes] = np.sign(local[rows, axes])
        return normals
    outer, inner, half = component.size
    axis = component.axis
    axial = local[:, axis].copy()
    local[:, axis] = 0
    radius = np.linalg.norm(local, axis=1)
    normals = _unit(local, np)
    if inner:
        normals[radius < (inner + outer) / 2] *= -1
    cap = np.abs(axial) >= (half - 1e-5)
    normals[cap] = 0
    normals[cap, axis] = np.sign(axial[cap])
    return normals


def _shadow(parts, points, light, np):
    light_ray = np.asarray(light, dtype=np.float32) - points
    distance = np.linalg.norm(light_ray, axis=1)
    direction = _unit(light_ray, np)
    inverse = _inverse(direction, np)
    visible = np.ones(len(points), dtype=bool)
    for component in parts:
        rows = np.flatnonzero(visible)
        if not rows.size:
            break
        hits = _distance(component, points[rows], direction[rows], inverse[rows], np)
        visible[rows[hits < distance[rows]]] = False
    return visible


def _render_rays(frame, u, v, np):
    eye, parts = _scene(frame)
    origin = np.asarray(eye, dtype=np.float32)
    forward = _unit(np.asarray(TARGET, dtype=np.float32) - origin, np)
    right = _unit(np.cross(forward, (0, 1, 0)).astype(np.float32), np)
    up = np.cross(right, forward)
    direction = _unit(forward + (APERTURE / FOCAL_LENGTH) *
                      (u[:, None] * right + v[:, None] * up * HEIGHT / WIDTH), np)
    inverse = _inverse(direction, np)
    distance = np.where(direction[:, 1] < 0, -origin[1] * inverse[:, 1], np.inf)
    indices = np.full(len(direction), -1, dtype=np.int16)
    for index, component in enumerate(parts):
        hit = _distance(component, origin, direction, inverse, np)
        front = hit < distance
        distance[front], indices[front] = hit[front], index
    surface = distance < 100
    points = origin + np.minimum(distance[:, None], 100) * direction
    normals = np.zeros_like(points)
    normals[surface, 1] = 1
    base = np.broadcast_to(np.asarray(MATERIALS['Slate'].color, dtype=np.float32), points.shape).copy()
    metallic = np.zeros(len(direction), dtype=np.float32)
    roughness = np.full_like(metallic, MATERIALS['Slate'].roughness)
    emission = np.zeros_like(metallic)
    for index, component in enumerate(parts):
        hit = indices == index
        material = MATERIALS[component.material]
        normals[hit] = _normal(component, points[hit], np)
        base[hit], metallic[hit], roughness[hit], emission[hit] = (
            material.color, material.metallic, material.roughness, material.emission,
        )

    # Low-frequency grain and a broad pool of light give the matte deck a scale cue.
    floor = indices == -1
    x, z = points[floor, 0], points[floor, 2]
    grain = 0.98 + 0.025 * np.sin(x * 223 + z * 111) * np.sin(x * 117 - z * 151)
    pool = 0.63 + 0.51 * np.exp(-(x * x + (z - 0.3) ** 2) / 18)
    base[floor] *= (grain * pool)[:, None]
    rgb = base * (0.47 + emission[:, None])
    reflect = 2 * _dot(-direction, normals, np)[:, None] * normals + direction
    rgb += base * metallic[:, None] * (0.30 + 0.48 * np.maximum(reflect[:, 1:2], 0))
    key = (-3.6, 5.6, 4.0)
    shadows = np.ones(len(direction), dtype=np.float32)
    nearby = surface & (np.abs(points[:, 0]) < 4.3) & (np.abs(points[:, 2]) < 2.4)
    shadow_origin = points[nearby] + normals[nearby] * 0.002
    sample_offsets = ((-0.54, -0.32), (-0.22, 0.54), (0.17, -0.62), (0.59, 0.32))
    visibility = np.zeros(len(shadow_origin), dtype=np.float32)
    for offset_x, offset_z in sample_offsets:
        visibility += _shadow(parts, shadow_origin, (key[0] + offset_x, key[1], key[2] + offset_z), np)
    shadows[nearby] = 0.23 + 0.77 * visibility / len(sample_offsets)
    lights = (
        (key, (1.23, 0.93, 0.68), shadows, 1.0),
        ((3.8, 3.5, -4.0), (0.25, 0.73, 1.0), 1.0, 0.95),
        ((1.0, 2.2, 6.5), (0.34, 0.43, 0.52), 1.0, 0.40),
    )
    for position, tint, visibility, strength in lights:
        illumination = _unit(np.asarray(position, dtype=np.float32) - points, np)
        diffuse = np.maximum(_dot(normals, illumination, np), 0)
        half = _unit(illumination - direction, np)
        highlight = np.maximum(_dot(normals, half, np), 0) ** (3 / roughness ** 2)
        specular = 0.07 + 0.72 * metallic
        rgb += (base * diffuse[:, None] * (1 - 0.52 * metallic[:, None]) +
                (specular * highlight * (diffuse > 0))[:, None]) * np.asarray(tint, dtype=np.float32) * (
                    strength * np.broadcast_to(visibility, diffuse.shape)[:, None]
                )
    vignette = 1 - 0.39 * (u ** 2 + v ** 2)
    rgb *= vignette[:, None]
    rgb /= 1 + 0.20 * rgb
    haze = np.clip((distance - 28) / 45, 0, 1)[:, None]
    rgb = rgb * (1 - haze) + np.asarray((0.019, 0.031, 0.037), dtype=np.float32) * haze
    normal_rgb = np.where(surface[:, None], normals * 0.5 + 0.5, 0)
    depth = np.where(surface, np.minimum(distance, 100) * _dot(direction, forward, np), 0)
    return rgb, normal_rgb, depth, indices


def _render(frame, np):
    u, v = np.meshgrid((np.arange(WIDTH, dtype=np.float32) + 0.5) / WIDTH - 0.5,
                       0.5 - (np.arange(HEIGHT, dtype=np.float32) + 0.5) / HEIGHT)
    rgb, normals, depth, indices = _render_rays(frame, u.ravel(), v.ravel(), np)
    rgb = rgb.reshape(HEIGHT, WIDTH, 3)
    indices = indices.reshape(HEIGHT, WIDTH)
    edges = np.zeros((HEIGHT, WIDTH), dtype=bool)
    horizontal = (indices[:, 1:] != indices[:, :-1]) | (np.max(np.abs(np.diff(rgb, axis=1)), axis=2) > 0.075)
    vertical = (indices[1:] != indices[:-1]) | (np.max(np.abs(np.diff(rgb, axis=0)), axis=2) > 0.075)
    edges[:, 1:] |= horizontal
    edges[:, :-1] |= horizontal
    edges[1:] |= vertical
    edges[:-1] |= vertical
    # Keep Utility at one physical surface sample. Integrate subpixel Beauty edges.
    edge_rgb = np.zeros((np.count_nonzero(edges), 3), dtype=np.float32)
    for sample_x, sample_y in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
        edge_rgb += _render_rays(frame, u[edges] + sample_x / WIDTH, v[edges] + sample_y / HEIGHT, np)[0]
    rgb[edges] = edge_rgb * 0.25
    return rgb, normals.reshape(HEIGHT, WIDTH, 3), depth.reshape(HEIGHT, WIDTH)


def _write_exr(path, pixels, product, frame, openexr, np, *, depth=None, omit_blue=False):
    channels = {name: np.ascontiguousarray(pixels[:, :, index], dtype=np.float32)
                for index, name in enumerate('RGB') if name != 'B' or not omit_blue}
    if depth is not None:
        channels['Z'] = np.ascontiguousarray(depth, dtype=np.float32)
    header = {
        'type': openexr.scanlineimage,
        'compression': openexr.ZIP_COMPRESSION,
        'colorInteropID': PRODUCTS[product][1],
        'software': 'Domino UPD Copperline CPU Reference Renderer',
        'dominoPass': product.lower(),
        'dominoFrame': frame,
        'dominoPreviewEncoding': 'data' if depth is not None else 'linear',
        'comments': ('World XYZ hit normals encoded into RGB as n*0.5+0.5. Z is camera-space depth in meters.'
                     if depth is not None else 'Synthetic Copperline assembly in linear Rec.709 primaries.'),
    }
    openexr.File(header, channels, num_threads=2).write(str(path))


def _write_images(staged, openexr, np):
    for name in ('delivery', 'redelivery'):
        (staged / name / 'images').mkdir(parents=True)
    for frame in FRAMES:
        beauty, normals, depth = _render(frame, np)
        beauty_path = staged / 'redelivery' / 'images' / f'beauty.{frame}.exr'
        utility_path = staged / 'redelivery' / 'images' / f'utility.{frame}.exr'
        _write_exr(beauty_path, beauty, 'Beauty', frame, openexr, np)
        _write_exr(utility_path, normals, 'Utility', frame, openexr, np, depth=depth)
        original = staged / 'delivery' / 'images'
        if frame != MISSING_BEAUTY:
            copyfile(beauty_path, original / beauty_path.name)
        if frame == MISSING_UTILITY_CHANNEL:
            _write_exr(original / utility_path.name, normals, 'Utility', frame, openexr, np, depth=depth, omit_blue=True)
        else:
            copyfile(utility_path, original / utility_path.name)


def _write_contracts(staged):
    contracts = staged / 'contracts'
    contracts.mkdir()
    for product, (channels, color_id, _) in PRODUCTS.items():
        name = product.lower()
        contract = {
            'contract_version': '0.2', 'contract_id': f'copperline-cpu-reference-{name}', 'artifacts': [],
            'sequences': [{
                'pattern': f'images/{name}.{{frame}}.exr', 'first_frame': FRAMES.start,
                'last_frame': FRAMES.stop - 1, 'padding': 4, 'width': WIDTH, 'height': HEIGHT,
                'channels': channels, 'color_interop_id': color_id, 'dependencies': [],
            }],
        }
        (contracts / f'{name}.json').write_text(json.dumps(contract, indent=2) + '\n', encoding='utf-8')


def _tube_mesh(geometry, outer, inner, half, axis, gf):
    sides = 96
    points = []
    for radius, offset in ((outer, -half), (outer, half), (inner, -half), (inner, half)):
        for segment in range(sides):
            theta = math.tau * segment / sides
            point = [0.0, 0.0, 0.0]
            point[axis] = offset
            point[(axis + 1) % 3] = radius * math.cos(theta)
            point[(axis + 2) % 3] = radius * math.sin(theta)
            points.append(gf.Vec3f(*point))
    faces = []
    for a in range(sides):
        b = (a + 1) % sides
        faces.extend((
            (a, b, b + sides, a + sides),
            (a + 2 * sides, a + 3 * sides, b + 3 * sides, b + 2 * sides),
            (a, a + 2 * sides, b + 2 * sides, b),
            (a + sides, b + sides, b + 3 * sides, a + 3 * sides),
        ))
    geometry.CreatePointsAttr(points)
    geometry.CreateFaceVertexCountsAttr([4] * len(faces))
    geometry.CreateFaceVertexIndicesAttr([point for face in faces for point in face])
    geometry.CreateSubdivisionSchemeAttr('none')
    geometry.CreateExtentAttr([gf.Vec3f(*[min(p[i] for p in points) for i in range(3)]),
                               gf.Vec3f(*[max(p[i] for p in points) for i in range(3)])])


def _usd_geometry(stage, component, usd_geom, gf):
    path = f'/Copperline/Assembly/{component.name}'
    if component.shape == 'box':
        geometry = usd_geom.Cube.Define(stage, path)
        geometry.CreateSizeAttr(2)
        geometry.AddTranslateOp().Set(gf.Vec3d(*component.center))
        geometry.AddScaleOp().Set(gf.Vec3f(*component.size))
        return geometry, None
    if component.shape == 'sphere':
        geometry = usd_geom.Sphere.Define(stage, path)
        geometry.CreateRadiusAttr(component.size[0])
        radius = component.size[0]
        geometry.CreateExtentAttr([gf.Vec3f(-radius), gf.Vec3f(radius)])
    else:
        outer, inner, half = component.size
        if inner:
            geometry = usd_geom.Mesh.Define(stage, path)
            _tube_mesh(geometry, outer, inner, half, component.axis, gf)
        else:
            geometry = usd_geom.Cylinder.Define(stage, path)
            geometry.CreateAxisAttr('XYZ'[component.axis])
            geometry.CreateRadiusAttr(outer)
            geometry.CreateHeightAttr(2 * half)
            bounds = [outer, outer, outer]
            bounds[component.axis] = half
            geometry.CreateExtentAttr([gf.Vec3f(*[-bound for bound in bounds]), gf.Vec3f(*bounds)])
    placement = geometry.AddTranslateOp()
    placement.Set(gf.Vec3d(*component.center))
    return geometry, placement


def _usd_materials(stage, gf, sdf, usd_shade):
    materials = {}
    for name, properties in MATERIALS.items():
        path = f'/Copperline/Materials/{name}'
        material = usd_shade.Material.Define(stage, path)
        shader = usd_shade.Shader.Define(stage, f'{path}/PreviewSurface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor', sdf.ValueTypeNames.Color3f).Set(gf.Vec3f(*properties.color))
        shader.CreateInput('metallic', sdf.ValueTypeNames.Float).Set(properties.metallic)
        shader.CreateInput('roughness', sdf.ValueTypeNames.Float).Set(properties.roughness)
        if properties.emission:
            emission = gf.Vec3f(*[value * properties.emission for value in properties.color])
            shader.CreateInput('emissiveColor', sdf.ValueTypeNames.Color3f).Set(emission)
        material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
        materials[name] = material
    return materials


def _camera_to_world(eye, target, gf):
    view = gf.Matrix4d(1).SetLookAt(gf.Vec3d(*eye), gf.Vec3d(*target), gf.Vec3d(0, 1, 0))
    return view.GetInverse()


def _stage_time(stage):
    stage.SetMetadata('renderSettingsPrimPath', SETTINGS)
    stage.SetStartTimeCode(FRAMES.start)
    stage.SetEndTimeCode(FRAMES.stop - 1)
    stage.SetTimeCodesPerSecond(24)
    stage.SetFramesPerSecond(24)


def _products(stage, destination, usd_render, *, scene):
    product_paths = []
    for name, (_, _, variables) in PRODUCTS.items():
        product = usd_render.Product.Define(stage, f'/Render/Products/{name}')
        product_paths.append(product.GetPath())
        product.CreateProductTypeAttr('raster')
        product.CreateOrderedVarsRel().SetTargets(variables)
        filename = product.CreateProductNameAttr()
        filename.Set((destination / f'{name.lower()}.{FRAMES.start}.exr').as_posix())
        for frame in FRAMES:
            filename.Set((destination / f'{name.lower()}.{frame}.exr').as_posix(), frame)
        if not scene:
            product.GetPrim().SetDocumentation('Binding to CPU reference evidence. Render scene.usda for native output.')
    return product_paths


def _write_stages(staged, output):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdRender, UsdShade

    scene = Usd.Stage.CreateNew(str(staged / 'scene.usda'))
    _stage_time(scene)
    UsdGeom.SetStageUpAxis(scene, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(scene, 1.0)
    scene.SetDefaultPrim(UsdGeom.Xform.Define(scene, '/Copperline').GetPrim())
    UsdGeom.Xform.Define(scene, '/Copperline/Assembly')
    materials = _usd_materials(scene, Gf, Sdf, UsdShade)
    assemblies = [_scene(frame) for frame in FRAMES]
    for index, component in enumerate(assemblies[0][1]):
        geometry, placement = _usd_geometry(scene, component, UsdGeom, Gf)
        UsdShade.MaterialBindingAPI.Apply(geometry.GetPrim()).Bind(materials[component.material])
        if placement is not None and any(parts[index].center != component.center for _, parts in assemblies):
            for frame, (_, parts) in zip(FRAMES, assemblies):
                placement.Set(Gf.Vec3d(*parts[index].center), frame)
    floor = UsdGeom.Cube.Define(scene, '/Copperline/Floor')
    floor.CreateSizeAttr(2)
    floor.AddTranslateOp().Set(Gf.Vec3d(0, -0.025, 0))
    floor.AddScaleOp().Set(Gf.Vec3f(40, 0.025, 40))
    UsdShade.MaterialBindingAPI.Apply(floor.GetPrim()).Bind(materials['Slate'])

    camera = UsdGeom.Camera.Define(scene, '/Copperline/Camera')
    camera.CreateFocalLengthAttr(FOCAL_LENGTH)
    camera.CreateHorizontalApertureAttr(APERTURE)
    camera.CreateVerticalApertureAttr(APERTURE * HEIGHT / WIDTH)
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.05, 200))
    transform = camera.AddTransformOp()
    transform.Set(_camera_to_world(assemblies[0][0], TARGET, Gf))
    for frame, (eye, _) in zip(FRAMES, assemblies):
        transform.Set(_camera_to_world(eye, TARGET, Gf), frame)

    lighting = (
        ('WarmKey', (-3.6, 5.6, 4.0), (1.0, 0.78, 0.57), 1400.0, 3.5),
        ('CoolRim', (3.8, 3.5, -4.0), (0.32, 0.73, 1.0), 1150.0, 3.0),
        ('Fill', (1.0, 2.2, 6.5), (0.75, 0.88, 1.0), 430.0, 4.0),
    )
    for name, position, color, intensity, width in lighting:
        light = UsdLux.RectLight.Define(scene, f'/Copperline/Lights/{name}')
        light.CreateWidthAttr(width)
        light.CreateHeightAttr(width * 0.60)
        api = light.LightAPI()
        api.CreateIntensityAttr(intensity)
        api.CreateColorAttr(Gf.Vec3f(*color))
        api.CreateNormalizeAttr(True)
        light.AddTransformOp().Set(_camera_to_world(position, TARGET, Gf))

    for name, kind, source in (('C', 'color3f', 'C'), ('N', 'normal3f', 'N'),
                              ('Z', 'float', 'ray:hitPz')):
        variable = UsdRender.Var.Define(scene, f'/Render/Vars/{name}')
        variable.CreateDataTypeAttr(kind)
        variable.CreateSourceTypeAttr('raw')
        variable.CreateSourceNameAttr(source)
    settings = UsdRender.Settings.Define(scene, SETTINGS)
    settings.CreateResolutionAttr(Gf.Vec2i(WIDTH, HEIGHT))
    settings.CreateCameraRel().SetTargets([camera.GetPath()])
    settings.CreateProductsRel().SetTargets(_products(scene, output / 'karma' / 'images', UsdRender, scene=True))
    if not scene.GetRootLayer().Save():
        raise OSError('Could not save scene.usda.')

    (staged / 'karma' / 'images').mkdir(parents=True)
    for name, directory in (('original', 'delivery'), ('corrected', 'redelivery')):
        binding = Usd.Stage.CreateNew(str(staged / f'{name}.usda'))
        binding.GetRootLayer().subLayerPaths = ['scene.usda']
        binding.SetDefaultPrim(binding.GetPrimAtPath('/Copperline'))
        UsdGeom.SetStageUpAxis(binding, UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(binding, 1.0)
        _stage_time(binding)
        _products(binding, output / directory / 'images', UsdRender, scene=False)
        if not binding.GetRootLayer().Save():
            raise OSError(f'Could not save {name}.usda.')


README = '''Copperline | Orbital Pump Assembly
Domino UPD synthetic Houdini and OpenEXR demo

This animated assembly uses 768 x 432 floating-point OpenEXRs at frames 1011–1018.
The included CPU renderer generated these reference pixels. It shares the
camera, materials, and geometry with the native render scene in scene.usda.

1. Use this directory as DOMINO_UPD_WORKSPACE for the local service and panel.
2. Load original.usda as a USD stage file. Use /Render/Settings.
3. Check /Render/Products/Beauty with contracts/beauty.json. Frame 1015 is absent.
4. Check /Render/Products/Utility with contracts/utility.json. Frame 1016 contains
   G, R, and Z; the B channel is genuinely absent from the file.
5. Load corrected.usda and check both products with the same receiver contracts.
6. Compare the corresponding original and corrected reports. Inspect frame 1016
   in each Utility sequence and frame 1015 in each Beauty sequence.

Beauty stores linear Rec.709 RGB. Utility stores encoded world-space hit normals
in its RGB channels and camera-space depth in Z, measured in meters.

For native rendering, open scene.usda in Solaris via a Sublayer LOP and frame
the /Copperline/Camera camera. The assembly, materials, lights, camera animation,
and render products are inspectable. /Render/Settings uses separate output
paths under karma/images so native renders do not change the reference evidence.
Karma's normal and depth render variables have renderer-specific channel names.
The receiver contracts apply to the CPU reference EXRs.

The USD product names are absolute. Generate a new demo at its final location.
'''


def build_demo(output: Path) -> None:
    """Generate a demo at a caller-owned new local destination."""
    output = Path(os.path.abspath(output))
    require_directory_path(output.parent, allow_missing=True)
    if os.path.lexists(output):
        raise FileExistsError(f'Demo output already exists: {output}')
    try:
        import numpy as np
        import OpenEXR
        from pxr import Usd  # Check dependency before staging any output.
    except ImportError as exc:
        raise RuntimeError('Install requirements-exr.txt and requirements-usd.txt in the demo environment.') from exc

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.visual-demo-', dir=output.parent) as temporary:
        staged = Path(temporary) / 'demo'
        staged.mkdir()
        _write_stages(staged, output)
        _write_contracts(staged)
        _write_images(staged, OpenEXR, np)
        (staged / 'README.txt').write_text(README, encoding='utf-8')
        _publish(staged, output)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='new demo directory inside this checkout')
    args = parser.parse_args(argv)
    output = Path(os.path.abspath(args.output))
    if output == ROOT or not output.is_relative_to(ROOT):
        parser.error('--output must be inside this checkout.')
    try:
        build_demo(output)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'Could not build visual demo: {exc}\n')
    print(output)


if __name__ == '__main__':
    main()
