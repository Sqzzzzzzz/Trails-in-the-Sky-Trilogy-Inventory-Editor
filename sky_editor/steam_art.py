"""Load the chapter illustrations and logos packaged with the editor."""

import hashlib

from PySide6.QtGui import QImage

from . import GAMES
from .catalog import ASSETS
from .storage import read_limited

# Qt can decode even half a JPEG at its original dimensions. Verify the bytes
# before decoding so a truncated or swapped resource cannot pass the self-test.
_SHA256 = {
    "fc.jpg": "c1d56685f668f832bf60507d2743c5d157254854c70a2e5b8e621d80690ff210",
    "fc-logo.png": "fc3b3b73e94b96f15a0dc8dd5e72fc4f540e62caad9c77697bd7f5ecd42d9129",
    "sc.jpg": "62a1531139c907dae2e8d9502ece82c38388897b0bdc504626545d0dad4e0413",
    "sc-logo.png": "2d8528f64d0280602c301a0978a6bae9ad421502a46ab4f2a1b7cc4d3a3193fa",
    "3rd.jpg": "00c1e1ca60a9686420780b89cd9e351561c1fff9e6a62d312557d855ef232ed0",
    "3rd-logo.png": "8e8ccfc949ce7d7efeed052a6a5f586796f6754b116f57b3eb241e6662f40887",
}
_LOGO_SIZE = {"fc": (626, 360), "sc": (552, 298), "3rd": (562, 360)}
# Only the six verified digests above can populate this cache.
_DECODED: dict[str, QImage] = {}


def _read_image(name: str, dimensions: tuple[int, int]) -> QImage:
    try:
        data = read_limited(ASSETS / "banners" / name, 1 << 20)
    except OSError as exc:
        raise ValueError(f"Missing banner image: {name}") from exc
    digest = hashlib.sha256(data).hexdigest()
    if digest != _SHA256[name]:
        raise ValueError(f"Invalid banner image: {name}")
    image = _DECODED.get(digest)
    if image is None:
        image = QImage.fromData(data)
        if image.size().toTuple() != dimensions:
            raise ValueError(f"Cannot decode banner image: {name}")
        _DECODED[digest] = image
    # QImage shares the decoded pixels until a caller modifies its copy.
    return QImage(image)


def load_artwork(game: str) -> tuple[QImage, QImage]:
    """Return both built-in images for the selected game or fail explicitly."""
    if game not in GAMES:
        raise ValueError(game)
    return _read_image(f"{game}.jpg", (1920, 620)), _read_image(f"{game}-logo.png", _LOGO_SIZE[game])
