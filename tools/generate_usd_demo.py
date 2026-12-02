"""Build a local USD inspection demo from the checked-in synthetic EXR fixture."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

if __package__:
    from .build_nuke_bundle import ROOT, require_directory_path, unlinked_metadata
else:
    from build_nuke_bundle import ROOT, require_directory_path, unlinked_metadata


FIXTURE = ROOT / "fixtures" / "exr"
FRAMES = range(1001, 1004)
SETTINGS = "/Render/Settings"
PRODUCTS = ("Beauty", "Utility")
COLOR_METADATA = Path("metadata/color.json")


README = """Domino UPD Houdini USD demo

Use this directory as DOMINO_UPD_WORKSPACE for the local service and Houdini.
Open the Domino UPD shelf panel. Choose USD stage file, select original.usda,
and click Read USD products. Leave Render settings blank to use /Render/Settings.

1. Select /Render/Products/Beauty and choose contracts/beauty.json as the
   receiver requirements. Click Check delivery. Frame 1002 is missing.
   Click View full report to see the saved run.
2. Keep original.usda, select /Render/Products/Utility and contracts/utility.json,
   and check again. All three Utility frames pass.
3. Choose corrected.usda and read its products. Select /Render/Products/Beauty
   with the same contracts/beauty.json. All three Beauty frames now pass.
   Open the new saved report and compare it with the original Beauty run.

These stages only describe already-staged synthetic EXRs. They do not have
geometry or camera data for rendering. Product paths are absolute, so regenerate
the demo at its destination if you need it in a different directory.
"""


def _read_regular(path: Path) -> bytes:
    if not stat.S_ISREG(unlinked_metadata(path).st_mode):
        raise ValueError(f"Expected a regular fixture file: {path}")
    return path.read_bytes()


def _read_fixture() -> tuple[dict, bytes, dict[int, bytes]]:
    source = FIXTURE / "delivery"
    for directory in (source / "images", source / "metadata"):
        require_directory_path(directory)
    receiver = json.loads(_read_regular(FIXTURE / "contract.json").decode("utf-8"))
    metadata = _read_regular(source / COLOR_METADATA)
    if not isinstance(receiver, dict) or receiver.get("contract_version") != "0.2":
        raise ValueError("The synthetic fixture must have a 0.2 receiver contract.")
    sequences = receiver.get("sequences")
    expected = {
        "pattern": "images/shot.{frame}.exr", "first_frame": FRAMES.start,
        "last_frame": FRAMES.stop - 1, "padding": 4, "width": 4, "height": 3,
        "channels": ["R", "G", "B"], "color_interop_id": "lin_rec709_scene",
        "dependencies": [COLOR_METADATA.as_posix()],
    }
    if sequences != [expected]:
        raise ValueError("The synthetic fixture must describe its three 4-by-3 RGB EXRs.")
    if receiver.get("artifacts") != [{"path": COLOR_METADATA.as_posix(), "sha256": sha256(metadata).hexdigest()}]:
        raise ValueError("Synthetic fixture metadata must match the receiver checksum.")
    images = {}
    for frame in FRAMES:
        image = _read_regular(source / "images" / f"shot.{frame:04d}.exr")
        if not image.startswith(b"\x76\x2f\x31\x01"):
            raise ValueError(f"Invalid synthetic EXR for frame {frame}.")
        images[frame] = image
    return receiver, metadata, images


def _write_stage(path: Path, delivery: Path, resolution, usd, usd_render) -> None:
    stage = usd.Stage.CreateInMemory()
    stage.SetMetadata("renderSettingsPrimPath", SETTINGS)
    stage.SetStartTimeCode(FRAMES.start)
    stage.SetEndTimeCode(FRAMES.stop - 1)
    settings = usd_render.Settings.Define(stage, SETTINGS)
    settings.CreateResolutionAttr(resolution)
    product_paths = []
    for product in PRODUCTS:
        render_product = usd_render.Product.Define(stage, f"/Render/Products/{product}")
        product_paths.append(render_product.GetPath())
        render_product.CreateProductTypeAttr().Set("raster")
        name = render_product.CreateProductNameAttr()
        for frame in FRAMES:
            image = (delivery / "images" / f"{product.lower()}.{frame:04d}.exr").as_posix()
            name.Set(image, frame)
    settings.CreateProductsRel().SetTargets(product_paths)
    if not stage.GetRootLayer().Export(str(path)):
        raise OSError(f"Could not write USD stage: {path}")


def _publish(staged: Path, output: Path) -> None:
    if os.name == "nt":
        staged.rename(output)
        return

    # Reserve the destination before renaming. POSIX rename can otherwise
    # replace an existing empty directory.
    output.mkdir()
    try:
        staged.rename(output)
    except OSError:
        output.rmdir()
        raise


def build_demo(output: Path) -> None:
    output = Path(os.path.abspath(output))
    require_directory_path(output.parent, allow_missing=True)
    if os.path.lexists(output):
        raise FileExistsError(f"Demo output already exists: {output}")
    if output.is_relative_to(FIXTURE):
        raise ValueError("Choose a demo output directory outside the source fixture.")
    receiver, metadata, images = _read_fixture()
    try:
        from pxr import Gf, Usd, UsdRender
    except ImportError as exc:
        raise RuntimeError("Install usd-core in the environment used to generate the demo.") from exc

    sequence = receiver["sequences"][0]
    resolution = Gf.Vec2i(sequence["width"], sequence["height"])
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".usd-demo-", dir=output.parent) as temporary:
        staged = Path(temporary) / "demo"
        contracts = staged / "contracts"
        contracts.mkdir(parents=True)
        for product in PRODUCTS:
            name = product.lower()
            contract = {
                **receiver,
                "contract_id": f"houdini-usd-demo-{name}",
                "sequences": [{**sequence, "pattern": f"images/{name}.{{frame}}.exr"}],
            }
            (contracts / f"{name}.json").write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")

        for delivery, stage in (("delivery", "original.usda"), ("redelivery", "corrected.usda")):
            folder = staged / delivery
            (folder / "images").mkdir(parents=True)
            (folder / COLOR_METADATA.parent).mkdir()
            (folder / COLOR_METADATA).write_bytes(metadata)
            for product in PRODUCTS:
                for frame, image in images.items():
                    if (delivery, product, frame) == ("delivery", "Beauty", 1002):
                        continue
                    (folder / "images" / f"{product.lower()}.{frame:04d}.exr").write_bytes(image)
            _write_stage(staged / stage, output / delivery, resolution, Usd, UsdRender)
        (staged / "README.txt").write_text(README, encoding="utf-8")
        _publish(staged, output)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new demo directory inside this checkout")
    args = parser.parse_args(argv)
    output = Path(os.path.abspath(args.output))
    if output == ROOT or not output.is_relative_to(ROOT):
        parser.error("--output must be inside this checkout")
    try:
        build_demo(output)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Could not build USD demo: {exc}\n")
    print(output)


if __name__ == "__main__":
    main()
