"""Opt-in local synthetic nondestructive editing and OpenRaster qualification.

Requires an existing Pillow installation. No cloud calls, downloads, model
generated scripts, or modifications to user images. The source and overlay
remain separately editable in the ORA container.
"""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import time
import uuid
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from PIL import Image, ImageDraw, ImageChops

SIZE = (320, 240)

def png(image):
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()

def decode(raw):
    with Image.open(BytesIO(raw)) as image:
        return image.convert("RGBA")

def main():
    started = time.perf_counter()
    root = Path(__file__).resolve().parents[1] / ".state"
    root.mkdir(exist_ok=True)
    out = root / ("image-probe-" + uuid.uuid4().hex)
    out.mkdir(exist_ok=False)
    original = Image.new("RGBA", SIZE, (32,46,65,255))
    source_draw = ImageDraw.Draw(original)
    source_draw.rounded_rectangle((25,25,295,215), radius=24, fill=(66,105,143,255))
    source_draw.ellipse((95,55,225,185), fill=(217,145,63,255))
    source = png(original)
    (out / "source.png").write_bytes(source)
    # Requested synthetic edit: highlight the center with a translucent overlay.
    overlay = Image.new("RGBA", SIZE, (0,0,0,0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle((72,39,248,201), radius=24,
                           fill=(39,220,170,65), outline=(70,245,180,230), width=5)
    merged = Image.alpha_composite(original, overlay)
    preview = png(merged)
    (out / "preview.png").write_bytes(preview)
    image = ET.Element("image", {"w":"320","h":"240","name":"Synthetic editable edit","version":"0.0.3"})
    stack = ET.SubElement(image, "stack")
    for name, src in (("Highlight overlay","data/highlight.png"),("Original (unchanged)","data/source.png")):
        ET.SubElement(stack, "layer", {"name":name,"src":src,"opacity":"1.0",
            "visibility":"visible","composite-op":"svg:src-over","x":"0","y":"0"})
    ora = out / "synthetic-edit.ora"
    thumb = merged.copy()
    thumb.thumbnail((128,128))
    with ZipFile(ora, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("mimetype", "image/openraster", compress_type=ZIP_STORED)
        z.writestr("stack.xml", ET.tostring(image, encoding="utf-8", xml_declaration=True))
        z.writestr("data/highlight.png", png(overlay))
        z.writestr("data/source.png", source)
        z.writestr("mergedimage.png", preview)
        z.writestr("Thumbnails/thumbnail.png", png(thumb))
    # Reopen the actual saved artifact, verify layer order and byte-identical
    # source preservation, and reproduce the composite from its editable layers.
    with ZipFile(ora) as z:
        if z.testzip() is not None or z.infolist()[0].filename != "mimetype":
            raise RuntimeError("invalid OpenRaster archive")
        layers = ET.fromstring(z.read("stack.xml")).findall("./stack/layer")
        if [l.attrib["src"] for l in layers] != ["data/highlight.png","data/source.png"]:
            raise RuntimeError("incorrect layer order")
        if sha256(z.read("data/source.png")).digest() != sha256(source).digest():
            raise RuntimeError("source layer changed")
        rebuilt = Image.alpha_composite(decode(z.read("data/source.png")),
                                        decode(z.read("data/highlight.png")))
        if rebuilt.tobytes() != decode(z.read("mergedimage.png")).tobytes():
            raise RuntimeError("layer composite does not match preview")
        if ImageChops.difference(original.convert("RGB"),rebuilt.convert("RGB")).getbbox() is None:
            raise RuntimeError("edit did not alter the composite")
    print("SATELLIGENCE_IMAGE_PROBE " + json.dumps({
        "editable":str(ora), "preview":str(out/"preview.png"),
        "source":str(out/"source.png"), "layers":2, "size":list(SIZE),
        "source_sha256":sha256(source).hexdigest(), "ora_bytes":ora.stat().st_size,
        "elapsed_ms":round((time.perf_counter()-started)*1000)
    }))

if __name__ == "__main__":
    main()
