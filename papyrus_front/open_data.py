"""Optional read-only adapter for four public M7 volumes, release 20260413222639.

The CLI only uses this module with an explicit --public flag. Respect the
Vesuvius Challenge data license. The cache is per release and per volume.
"""

import json
import struct
import tempfile
import time
from pathlib import Path

import numpy as np

from .field import TILE, Field

BUCKET = "https://vesuvius-challenge-open-data.s3.amazonaws.com/"
VOLUMES = {
    "0139": "20250728140407",
    "0211": "20250821151803",
    "0841": "20250821151531",
    "1447": "20250521151220",
}
RELEASE = "20260413222639"


def level(code):
    if code not in VOLUMES:
        raise ValueError("Unknown M7 source")
    return (
        f"{BUCKET}PHerc{code}/representations/predictions/surfaces/"
        f"{VOLUMES[code]}-surface-{RELEASE}-surface-m7-L0-th0.2.zarr/0/"
    )


def download(url, limit, *, sparse=False):
    """Bound the response size. Only an explicit missing tile means zero."""
    import requests

    for attempt in range(4):
        try:
            with requests.get(
                url, stream=True, timeout=(8, 40), allow_redirects=False
            ) as response:
                if response.status_code == 404 and sparse:
                    return b""
                if response.status_code in (429, 500, 502, 503, 504):
                    raise requests.ConnectionError(
                        f"Service returned {response.status_code}"
                    )
                response.raise_for_status()
                if response.status_code != 200:
                    raise OSError(f"Unexpected response status {response.status_code}")
                data = bytearray()
                for chunk in response.iter_content(65536):
                    if len(data) + len(chunk) > limit:
                        raise ValueError("Oversized response")
                    data.extend(chunk)
                if not data:
                    raise ValueError("Unexpected empty response")
                return bytes(data)
        except (
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
        ):
            if attempt == 3:
                raise
            time.sleep(0.7 * 2**attempt)
    raise OSError("Could not read public data")


def save(dest, data):
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as file:
        temp = Path(file.name)
        file.write(data)
    try:
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)


def metadata(data):
    info = json.loads(data)
    expected = {
        "chunks": [TILE] * 3,
        "dtype": "|u1",
        "fill_value": 0,
        "filters": None,
        "order": "C",
        "zarr_format": 2,
        "dimension_separator": "/",
    }
    if (
        any(info.get(k, 1) != v for k, v in expected.items())
        or info["compressor"]["id"] != "blosc"
    ):
        raise ValueError("Unexpected public surface format")
    return tuple(info["shape"])


def decode(data, extent):
    from numcodecs import blosc

    if not data:
        return np.zeros(extent, np.uint8)
    if (
        len(data) < 16
        or struct.unpack_from("<I", data, 4)[0] != TILE**3
        or struct.unpack_from("<I", data, 12)[0] != len(data)
    ):
        raise ValueError("Damaged or incorrectly sized M7 block")
    tile = np.frombuffer(blosc.decompress(data), np.uint8).reshape((TILE,) * 3)
    return tile[tuple(slice(n) for n in extent)]


def public_field(code, cache, *, offline=False, **options):
    """Create a single lazy M7 Field. Reuse a cache between calls.

    Read only trusted cache directories. Use max_tiles to cap the number of
    volume requests per solver. Unavailable inputs raise even in offline mode.
    """
    url = level(code)
    root = Path(cache) / f"m7-{RELEASE}" / code
    root.mkdir(exist_ok=True, parents=True)
    path = root / ".zarray"
    if not path.is_file() and not offline:
        data = download(url + ".zarray", 65536)
        metadata(data)
        save(path, data)
    shape = metadata(path.read_bytes())

    def fetch(key, extent):
        tile = root / ("-".join(f"{k:03d}" for k in key) + ".bin")
        if tile.is_file() or offline:
            return decode(tile.read_bytes(), extent)
        data = download(url + "/".join(map(str, key)), TILE**3 + 65536, sparse=True)
        result = decode(data, extent)
        save(tile, data)
        return result

    return Field.from_tiles(shape, fetch, **options)
