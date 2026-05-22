"""shared/viewer_healthcheck.py
────────────────────────────────────────────────────────────────────────────
Mandatory post-generation viewer-surface verification.

Why : the user reviews ALL assets through the viewer (storyboard_viewer.py),
never on the filesystem directly. Multiple incidents over months where Claude
produced files in a path the viewer didn't scan, and reported "done" while
the user saw nothing. The rule is in CLAUDE.md §VIEWER FIRST.

Use at the end of any script that produces user-visible assets (thumbnails,
scenes, klein PNGs, list-cards, composites, etc.).

    from shared.viewer_healthcheck import assert_files_surface_in_viewer

    expected = ["v06_sommeil_p1_morning_jump", "v06_sommeil_p2_idea_after_sleep", ...]
    assert_files_surface_in_viewer(
        url="http://localhost:8765/thumbnails/compare?project=microlearning_youtube",
        expected_substrings=expected,
    )
    # → raises ViewerSurfaceError if any missing.

If viewer is not running, the check raises ViewerNotRunningError. Callers can
catch it to soften (e.g. allow CLI runs without viewer) but must NOT silently
swallow ViewerSurfaceError — that's the whole point.
"""
from __future__ import annotations

import urllib.error
import urllib.request


class ViewerHealthcheckError(RuntimeError):
    """Base class for viewer healthcheck failures."""


class ViewerNotRunningError(ViewerHealthcheckError):
    """Viewer is not reachable. Could be transient — caller may decide to retry."""


class ViewerSurfaceError(ViewerHealthcheckError):
    """Viewer is up, but the expected files are NOT in the rendered page.

    This is the bug we want to catch : files exist on disk but the viewer
    doesn't render them (wrong path, wrong naming, missing route, etc.).
    """

    def __init__(self, url: str, missing: list[str], found: list[str]):
        self.url = url
        self.missing = missing
        self.found = found
        super().__init__(
            f"{len(missing)}/{len(missing) + len(found)} files NOT surfaced in viewer at {url}:\n"
            + "\n".join(f"  - {f}" for f in missing[:20])
            + ("\n  ..." if len(missing) > 20 else "")
        )


def fetch_viewer_html(url: str, timeout: float = 10.0) -> str:
    """GET the viewer page. Raises ViewerNotRunningError if unreachable."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        raise ViewerNotRunningError(f"viewer not reachable at {url} ({e})") from e


def assert_files_surface_in_viewer(
    url: str,
    expected_substrings: list[str],
    *,
    raise_on_missing: bool = True,
    quiet: bool = False,
) -> tuple[list[str], list[str]]:
    """Verify every `expected_substring` appears in the HTML at `url`.

    Returns:
        (found, missing) — lists of substrings, partitioned.

    Raises:
        ViewerNotRunningError: viewer is down.
        ViewerSurfaceError: at least one expected substring is missing
            (only if raise_on_missing=True, the default).
    """
    html = fetch_viewer_html(url)
    found, missing = [], []
    for s in expected_substrings:
        if s in html:
            found.append(s)
        else:
            missing.append(s)

    if not quiet:
        if missing:
            print(f"\n✗ Viewer healthcheck FAILED : {len(missing)}/{len(expected_substrings)} missing at {url}")
            for f in missing[:20]:
                print(f"    - {f}")
            if len(missing) > 20:
                print(f"    ... and {len(missing) - 20} more")
        else:
            print(f"\n✓ Viewer healthcheck PASS : {len(found)}/{len(found)} files visible at {url}")

    if missing and raise_on_missing:
        raise ViewerSurfaceError(url=url, missing=missing, found=found)
    return found, missing


def main_cli() -> int:
    """CLI entrypoint : `python -m shared.viewer_healthcheck <url> <pattern> [<pattern> ...]`."""
    import sys
    if len(sys.argv) < 3:
        print("Usage : python -m shared.viewer_healthcheck <url> <substring> [<substring> ...]")
        return 2
    url = sys.argv[1]
    patterns = sys.argv[2:]
    try:
        assert_files_surface_in_viewer(url, patterns)
        return 0
    except ViewerNotRunningError as e:
        print(f"✗ {e}")
        return 3
    except ViewerSurfaceError:
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main_cli())
