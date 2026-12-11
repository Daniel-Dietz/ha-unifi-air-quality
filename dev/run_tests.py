"""Launch pytest after checking the JSON runtime and HA import aliases."""

import sys

from verify_json_runtime import verify_json_runtime


def main() -> int:
    """Verify the installed runtime and pass the supplied arguments to pytest."""
    verify_json_runtime()
    # HA 2026.12 requires its HTTP compatibility aliases before pytest plugins.
    __import__("homeassistant")
    import pytest  # noqa: PLC0415

    return pytest.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
