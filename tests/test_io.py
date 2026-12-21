"""Test CLI and on-disk interchange in temporary directories."""

import json

import numpy as np
import pytest
import zarr

from papyrus_front.__main__ import main
from papyrus_front.tifxyz import Chart, read, rectangle, seed_from_chart, write


def example(pitch=5, h=10, w=10):
    r, c = np.mgrid[:h, :w].astype("f")
    p = np.stack((41 + c * pitch, 37 + r * pitch, np.full_like(r, 61)), axis=-1)
    return Chart(p, np.ones((h, w), bool), float(pitch))


def disk(tmp_path):
    a = np.zeros((106, 210, 215), np.uint8)
    a[[49, 61, 73]] = 255
    name = tmp_path / "cube.zarr" / "0"
    zarr.save_array(str(name), a, chunks=(64, 64, 64))
    return name


def test_round_trip_and_preserve_existing(tmp_path):
    path = tmp_path / "test-segment.tifxyz"
    mesh = example()
    mesh.valid[3:5, 4:6] = False
    write(path, mesh)
    assert sorted(x.name for x in path.iterdir()) == [
        "meta.json",
        "x.tif",
        "y.tif",
        "z.tif",
    ]
    meta = json.loads((path / "meta.json").read_text())
    assert meta["uuid"] == "test-segment" and meta["scale"] == [0.2, 0.2]
    assert meta["bbox"] == [[41, 37, 61], [86, 82, 61]]
    before = (path / "x.tif").read_bytes()
    with pytest.raises(FileExistsError):
        write(path, example(10))
    assert before == (path / "x.tif").read_bytes()
    loaded = read(path)
    assert loaded.pitch == 5
    np.testing.assert_array_equal(loaded.valid, mesh.valid)
    np.testing.assert_array_equal(loaded.xyz[mesh.valid], mesh.xyz[mesh.valid])
    assert (loaded.xyz[~mesh.valid] == -1).all()
    with pytest.raises(ValueError):
        seed_from_chart(loaded)


def test_coarse_seed_subdivision():
    mesh = example(20, h=8, w=6)
    mesh.xyz[:, :, 2] += np.arange(8)[:, None] ** 2 * 0.012
    seed, pitch = seed_from_chart(mesh, (1, 2, 8, 6), 4)
    assert seed.shape == (25, 13, 3)
    assert pitch == 5
    np.testing.assert_array_equal(seed[::4, ::4], mesh.xyz[1:, 2:])
    np.testing.assert_allclose(np.diff(seed[:, :, 0], axis=1), 5, atol=1.0e-4)
    with pytest.raises(ValueError):
        seed_from_chart(mesh)
    with pytest.raises(ValueError):
        seed_from_chart(mesh, factor=0)


@pytest.mark.parametrize("box", [(-1, 0, 8, 8), (0, 1, 10, 9), (1, 3, 7, 3)])
def test_box_limits(box):
    with pytest.raises(ValueError):
        rectangle((8, 8), box)


def test_metadata_scale(tmp_path):
    mesh = example()
    path = tmp_path / "bad-scale"
    write(path, mesh)
    f = path / "meta.json"
    f.write_text(json.dumps({"format": "tifxyz", "scale": [0.2, 0.1]}))
    with pytest.raises(ValueError, match="anisotropic"):
        read(path)
    assert read(path, pitch=5.0).pitch == 5


def test_real_cli_grow_and_native_anchors(tmp_path, capsys):
    source = tmp_path / "source.tifxyz"
    out = tmp_path / "growth.tifxyz"
    stats = tmp_path / "diagnostics.npz"
    original = example(20, 7, 6)
    write(source, original)
    argv = [
        str(source),
        str(out),
        "--grow",
        "8",
        "--m7",
        str(disk(tmp_path)),
        "--subdivide",
        "4",
        "--tight",
        "--threads",
        "2",
        "--diagnostics",
        str(stats),
    ]
    main(argv)
    response = json.loads(capsys.readouterr().out)
    result = read(out)
    assert response["corrected"] and response["added"] == 25 * 8
    assert result.pitch == 5 and result.valid.all()
    np.testing.assert_array_equal(result.xyz[::4, :21:4], original.xyz)
    with np.load(stats) as data:
        assert data["known"].sum() == 25 * 21
        assert data["requested"].sum() == 25 * 8
        assert np.isfinite(data["support"][data["requested"]]).all()
    with pytest.raises(SystemExit):
        main(argv)


def test_real_cli_fill_hole(tmp_path):
    mesh = example(5, 24, 20)
    src = tmp_path / "broken"
    out = tmp_path / "fixed"
    mesh.valid[5:18, 4:16] = False
    write(src, mesh)
    argv = [
        str(src),
        str(out),
        "--m7",
        str(disk(tmp_path)),
        "--geometry-only",
        "--fill",
        "5",
        "4",
        "18",
        "16",
    ]
    with pytest.raises(SystemExit):
        main(argv[:-1] + ["17"])
    assert not out.exists()
    main(argv)
    repaired = read(out)
    np.testing.assert_allclose(repaired.xyz, mesh.xyz, atol=0.005)
    np.testing.assert_array_equal(read(src).valid, mesh.valid)


def test_write_rejects_invalid_vertices(tmp_path):
    grid = example()
    grid.xyz[3, 5] = np.nan
    with pytest.raises(ValueError):
        write(tmp_path / "bad", grid)
