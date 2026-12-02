"""Resolve named Solaris raster products from a composed, read-only USD stage."""

import math
import re
from dataclasses import dataclass
from pathlib import PureWindowsPath


_EXPRESSION = re.compile(r"[$`<>{}]|%(?:[0-9]*[A-Za-z]|%)|#{2,}")
_ORDINAL = re.compile(r"\$(?:N[0-9]?(?!\w)|\{N[0-9]?\})|<N[0-9]?>")
_DISPLAY_OUTPUTS = {"ip", "husk:null_raster"}


class UsdResolutionError(ValueError):
    """The stage cannot identify the requested EXR delivery."""


@dataclass(frozen=True)
class RenderProduct:
    settings_path: str
    product_path: str
    product_type: str
    output_path: str


@dataclass(frozen=True)
class RenderProductSequence:
    settings_path: str
    product_path: str
    product_type: str
    frames: tuple[int, ...]
    output_paths: tuple[str, ...]


def _prim_path(value, label):
    if (not isinstance(value, str) or not value.startswith("/")
            or not all(part.isidentifier() for part in value[1:].split("/"))):
        raise UsdResolutionError(f"{label} must be one absolute USD prim path. Got {value!r}.")
    return value


def _typed_prim(stage, path, type_name):
    prim = stage.GetPrimAtPath(path)
    if (not prim or prim.GetTypeName() != type_name
            or not prim.IsActive() or not prim.IsDefined() or prim.IsAbstract()):
        raise UsdResolutionError(f"{path} does not identify an active, defined {type_name} prim.")
    return prim


def resolve_pass_settings(stage, *, pass_path, settings_path=None, frame):
    """Identify one same-stage RenderSettings prim for a standard RenderPass."""
    if type(frame) not in (int, float) or not math.isfinite(frame):
        raise UsdResolutionError("Specify a finite numeric USD frame.")
    try:
        if not stage:
            raise UsdResolutionError("No composed USD stage is available.")
        pass_path = _prim_path(pass_path, "Render pass")
        render_pass = _typed_prim(stage, pass_path, "RenderPass")
        file_name = render_pass.GetAttribute("fileName")
        for asset in (file_name.Get(), file_name.Get(frame)):
            if asset or getattr(asset, "authoredPath", ""):
                raise UsdResolutionError(f"{pass_path} has an external fileName. Use a studio stage adapter.")
        command = render_pass.GetAttribute("command")
        if command.Get() or command.Get(frame):
            raise UsdResolutionError(f"{pass_path} has a custom render command. Use a studio stage adapter.")

        standard = {"fileName", "command", "passType", "renderSource", "inputPasses", "houdini:editable"}
        names = (prop.GetName() for prop in render_pass.GetAuthoredProperties())
        custom = [name for name in names if name not in standard and not name.startswith("collection:")]
        custom.extend(schema for schema in render_pass.GetAppliedSchemas() if not schema.startswith("CollectionAPI:"))
        if custom:
            options = ", ".join(sorted(custom))
            raise UsdResolutionError(f"{pass_path} has custom render pass options ({options}). Use a studio stage adapter.")

        # Husk's explicit settings take precedence over the pass's renderSource.
        if settings_path is None or settings_path == "":
            relation = render_pass.GetRelationship("renderSource")
            targets = relation.GetForwardedTargets() if relation else ()
            if len(targets) != 1:
                raise UsdResolutionError(f"{pass_path} must identify exactly one RenderSettings prim through renderSource.")
            settings_path = str(targets[0])
        settings_path = _prim_path(settings_path, "Render settings")
        _typed_prim(stage, settings_path, "RenderSettings")
        return settings_path
    except UsdResolutionError as error:
        raise UsdResolutionError(f"USD frame {frame}: {error}") from error
    except Exception as error:
        raise UsdResolutionError(f"USD frame {frame}: could not read the render pass: {error}") from error


def _settings_products(stage, settings_path, frame):
    if not stage:
        raise UsdResolutionError("No composed USD stage is available.")
    if settings_path is None or settings_path == "":
        settings_path = stage.GetMetadata("renderSettingsPrimPath")
        if not settings_path:
            raise UsdResolutionError(
                "The stage has no default renderSettingsPrimPath. Specify a RenderSettings prim."
            )
    settings_path = _prim_path(settings_path, "Render settings")
    settings = _typed_prim(stage, settings_path, "RenderSettings")
    relationship = settings.GetRelationship("products")
    targets = relationship.GetForwardedTargets() if relationship else ()
    if not targets:
        raise UsdResolutionError(f"{settings_path} has no explicitly related render products.")

    products = []
    for target in targets:
        path = _prim_path(str(target), f"Product relationship on {settings_path}")
        product = _typed_prim(stage, path, "RenderProduct")
        product_type = product.GetAttribute("productType").Get(frame)
        if not isinstance(product_type, str) or not product_type:
            raise UsdResolutionError(f"{path} has no readable productType.")
        products.append((path, product_type, product))
    return settings_path, products


def _output_at_frame(raw, frame, expand):
    if not isinstance(raw, str) or not raw.strip():
        return None
    if _ORDINAL.search(raw):
        raise UsdResolutionError("The output uses a render ordinal. Use a frame-number filename.")
    if "`" in raw:
        raise UsdResolutionError("The output contains an unevaluated HScript expression.")
    output = expand(raw, frame) if expand is not None else raw
    if not isinstance(output, str) or not output.strip():
        raise UsdResolutionError("Husk output expansion returned no filename.")
    if _EXPRESSION.search(output) or output.startswith("~"):
        raise UsdResolutionError(f"The output contains an unresolved filename expression: {output!r}.")
    return output


def _resolve_frame(stage, settings_path, frame, product_path, override, expand):
    try:
        settings_path, products = _settings_products(stage, settings_path, frame)
        membership = tuple((path, kind) for path, kind, _ in products)
        if product_path is not None and product_path != "":
            product_path = _prim_path(product_path, "Render product")
            products = [product for product in products if product[0] == product_path]
            if not products:
                raise UsdResolutionError(f"{product_path} is outside the products relationship on {settings_path}.")

        override = override(frame) if callable(override) else override
        if override is not None and not isinstance(override, str):
            raise UsdResolutionError("The output override must be a filename string.")
        if override:
            if "," in override:
                raise UsdResolutionError("Specify an effective output override for one product at a time.")
            if len(products) > 1:
                raise UsdResolutionError("Specify the render product that receives the output override.")

        matches = []
        for path, kind, product in products:
            if kind != "raster":
                if product_path or override:
                    raise UsdResolutionError(f"{path} has unsupported productType {kind!r}. Choose a raster product.")
                continue
            raw = override or product.GetAttribute("productName").Get(frame)
            output = _output_at_frame(raw, frame, expand)
            if override and output and "," in output:
                raise UsdResolutionError("The output override expanded to a comma-separated value.")
            if (output and output.lower() not in _DISPLAY_OUTPUTS
                    and PureWindowsPath(output).suffix.lower() == ".exr"):
                matches.append(RenderProduct(settings_path, path, kind, output))
            elif product_path or override:
                raise UsdResolutionError(f"{path} does not name an EXR file. Its effective product name is {output!r}.")
        if not matches:
            raise UsdResolutionError(f"{settings_path} has no raster products with an EXR filename.")
        return tuple(matches), membership
    except UsdResolutionError as error:
        raise UsdResolutionError(f"USD frame {frame}: {error}") from error
    except Exception as error:
        raise UsdResolutionError(f"USD frame {frame}: could not read the render output: {error}") from error


def resolve_products(stage, *, settings_path=None, frame, product_path=None, override=None, expand=None):
    """Return EXR products in relationship order at a Houdini frame/USD time code.

    An override supplied by the caller must already be associated with the given
    product, or the settings must have a single product. The optional expansion
    function accepts (name, frame) and returns the effective filename.
    """
    if type(frame) not in (int, float) or not math.isfinite(frame):
        raise UsdResolutionError("Specify a finite numeric USD frame.")
    products, _ = _resolve_frame(stage, settings_path, frame, product_path, override, expand)
    return products


def product_membership(stage, *, settings_path=None, frame):
    """Return settings identity and all product paths/types, including non-file siblings."""
    selected, products = _settings_products(stage, settings_path, frame)
    return selected, tuple((path, kind) for path, kind, _ in products)


def resolve_sequence(stage_at_frame, *, frames, settings_path=None, product_path=None,
                     override=None, expand=None):
    """Resolve each receiver frame before cooking the next stage.

    Return the exact filenames for comparison with the receiver's sequence.
    """
    frames = tuple(frames)
    if not frames or any(type(frame) is not int for frame in frames) or len(set(frames)) != len(frames):
        raise UsdResolutionError("Specify a nonempty sequence of distinct integer receiver frames.")

    first_products = None
    for frame in frames:
        try:
            stage = stage_at_frame(frame)
        except Exception as error:
            raise UsdResolutionError(f"USD frame {frame}: could not load the composed stage: {error}") from error
        products, membership = _resolve_frame(stage, settings_path, frame, product_path, override, expand)
        identity = tuple((product.settings_path, product.product_path) for product in products)
        if first_products is None:
            first_products = products
            first_identity = identity
            first_membership = membership
            paths = {product.product_path: [] for product in products}
        elif identity != first_identity or membership != first_membership:
            raise UsdResolutionError(f"USD frame {frame}: render settings or product membership changed across frames.")
        for product in products:
            paths[product.product_path].append(product.output_path)

    sequences = []
    for product in first_products:
        outputs = tuple(paths[product.product_path])
        if len({PureWindowsPath(output) for output in outputs}) != len(outputs):
            raise UsdResolutionError(f"{product.product_path} resolves multiple frames to the same filename.")
        sequences.append(RenderProductSequence(
            product.settings_path, product.product_path, product.product_type, frames, outputs,
        ))
    return tuple(sequences)
