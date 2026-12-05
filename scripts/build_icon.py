"""Prepare crisp Venti frog header PNG and multi-size Windows EXE icon."""
import base64
import io
import sys
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from venti_updater.branding import ICON_PNG_BASE64

source = Path("assets/venti-frog.png")
if source.is_file():
    image = Image.open(source).convert("RGBA")
    print("Using full-resolution Venti frog artwork:", source)
else:
    image = Image.open(io.BytesIO(base64.b64decode(ICON_PNG_BASE64))).convert("RGBA")
    print("Using embedded fallback logo; upload assets/venti-frog.png for full resolution")

bbox = image.getchannel("A").getbbox()
if not bbox:
    raise ValueError("Frog logo contains no visible pixels")
image = image.crop(bbox)
pad = max(image.size)
canvas = Image.new("RGBA", (pad, pad), (0, 0, 0, 0))
canvas.alpha_composite(image, ((pad-image.width)//2, (pad-image.height)//2))
image = canvas.resize((256, 256), Image.Resampling.LANCZOS)
output = Path("build")
output.mkdir(parents=True, exist_ok=True)
image.save(output / "venti_frog.ico", format="ICO",
           sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
image.resize((80,80), Image.Resampling.LANCZOS).save(
    output / "venti_frog_header.png", format="PNG", optimize=True)
print("Windows ICO size:", (output / "venti_frog.ico").stat().st_size)

