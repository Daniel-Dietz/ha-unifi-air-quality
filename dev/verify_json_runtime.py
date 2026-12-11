"""Require a patched JSON runtime and the absence of the affected distribution."""

from importlib.metadata import PackageNotFoundError, distribution, version
from pathlib import Path
from sysconfig import get_paths


def verify_json_runtime() -> None:
    """Fail closed unless the compatibility shim uses the patched native library."""
    try:
        distribution("orjson")
    except PackageNotFoundError:
        pass
    else:
        raise RuntimeError("The affected orjson distribution is still installed")
    for root in {get_paths()["purelib"], get_paths()["platlib"]}:
        if any(Path(root).rglob("orjson*.so")):
            raise RuntimeError("An original orjson native library remains installed")

    import meteorjson  # noqa: PLC0415
    import orjson  # noqa: PLC0415

    if (
        version("meteorjson") != "3.13.0"
        or version("meteorjson-orjson") != "0.1.0"
        or orjson.loads is not meteorjson.loads
        or orjson.dumps is not meteorjson.dumps
        or meteorjson.loads(meteorjson.dumps({"check": True})) != {"check": True}
    ):
        raise RuntimeError("The patched JSON runtime has not been verified")
    print(f"HA {version('homeassistant')}: meteorjson verified; original orjson absent")


if __name__ == "__main__":
    verify_json_runtime()
