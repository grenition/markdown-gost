from hashlib import sha256
from pathlib import Path

from markdown_gost.templates import register, schema_from_yaml

_HERE = Path(__file__).parent
LOGO_PATH = _HERE / "mirea-coursework-logo.png"
LOGO_KEY = f"images/{sha256(LOGO_PATH.read_bytes()).hexdigest()[:32]}"

register(
    "titlepage-mirea-coursework",
    f"{__name__}.render:render",
    schema_from_yaml(_HERE / "schema.yaml"),
    preview_fn=f"{__name__}.preview:render_preview",
)
