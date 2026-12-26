"""Optional page-level color signals for the original file, inside the inspect worker."""
from __future__ import annotations

import warnings
import zlib

import pikepdf as pdf


_DEVICE = {"/DeviceCMYK": "CMYK", "/DeviceRGB": "RGB", "/DeviceGray": "Gray",
           "/CalGray": "Gray", "/CalRGB": "RGB", "/Lab": "Lab",
           "/Separation": "Spot", "/DeviceN": "DeviceN"}
_DIRECT = {"k": "CMYK", "rg": "RGB", "g": "Gray"}


def _profile_color(profile):
    # Three channels can also mean Lab. Only decode the short header we need.
    if not isinstance(profile, pdf.Stream) or not 0 < profile.get("/Length", 0) <= 4194304:
        return "Unknown"
    compression = profile.get("/Filter")
    if isinstance(compression, pdf.Array) and len(compression) == 1:
        compression = compression[0]
    if compression is None:
        header = profile.read_raw_bytes()[:20]
    elif compression == pdf.Name.FlateDecode:
        header = zlib.decompressobj().decompress(profile.read_raw_bytes(), 20)
    else:
        return "Unknown"
    color = {(1, b"GRAY"): "Gray", (3, b"RGB "): "RGB", (3, b"Lab "): "Lab", (4, b"CMYK"): "CMYK"}
    return color.get((profile.get("/N"), header[16:20]), "Unknown")


def _space(value, resources, found, profiles, depth=0):
    if depth > 2:
        found.add("Unknown")
        return
    if isinstance(value, pdf.Name) and str(value) not in _DEVICE:
        value = resources.get("/ColorSpace", {}).get(str(value), value)
    array = isinstance(value, pdf.Array)
    token = value[0] if array else value
    head = str(token) if isinstance(token, pdf.Name) else ""
    if head == "/ICCBased" and array:
        found.add("ICC")
        profile = value[1]
        if profile.objgen not in profiles:
            profiles[profile.objgen] = _profile_color(profile)
        found.add(profiles[profile.objgen])
    elif head == "/Indexed" and array:
        _space(value[1], resources, found, profiles, depth + 1)
    else:
        found.add(_DEVICE.get(head, "Unknown"))


def _scan(obj, resources, found, seen, profiles, depth=0):
    if depth > 12 or len(seen) > 512:
        found.add("Unknown")
        return
    for args, operator in pdf.parse_content_stream(obj, "k K rg RG g G cs CS Do sh BI"):
        op = str(operator).lower()
        if op in _DIRECT:
            found.add(_DIRECT[op])
        elif op == "cs":
            _space(args[0], resources, found, profiles)
        elif op == "do":
            item = resources.get("/XObject", {}).get(str(args[0]))
            if item is None:
                found.add("Unknown")
                continue
            key = (item.objgen, getattr(resources, "objgen", None), depth)
            if key in seen:
                continue
            seen.add(key)
            if item.get("/Subtype") == pdf.Name.Form:
                _scan(item, item.get("/Resources", resources), found, seen, profiles, depth + 1)
            elif item.get("/Subtype") == pdf.Name.Image and not item.get("/ImageMask"):
                _space(item.get("/ColorSpace"), resources, found, profiles)
        else:
            found.add("Unknown")


def scan_colors(path):
    """Group page numbers by signal. Never infer pure CMYK from absent RGB."""
    groups, profiles = {}, {}
    with pdf.open(path) as doc:
        for number, page in enumerate(doc.pages, 1):
            found = set()
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", UserWarning)
                    _scan(page, page.obj.get("/Resources", {}), found, set(), profiles)
            except (pdf.PdfError, ValueError, TypeError, AttributeError, IndexError,
                    KeyError, RuntimeError, UserWarning, zlib.error):
                found.add("Unknown")
            if len(found - {"ICC", "Unknown"}) > 1:
                found.add("Mixed")
            for signal in sorted(found or {"Unknown"}):
                groups.setdefault(signal, []).append(number)
    return groups
