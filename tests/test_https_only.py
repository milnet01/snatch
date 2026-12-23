"""Every app-side network fetch goes through version._open_https.

SNAT-0074. urllib follows redirects and permits an https -> http downgrade,
so a startswith("https://") check on the URL asserts what was asked for, not
what arrived. _open_https checks resp.geturl() as well (STANDARDS.md 5.2).
The thumbnail fetch and the GitHub release check each called urlopen
directly and skipped that second check.

SNAT-0038: checking the final URL is not enough either. An https -> http ->
https chain ends on HTTPS, but its middle hop was readable and rewritable by
anyone on the path. So _open_https uses its own opener, whose redirect
handler refuses each hop before following it.

Asserted structurally, over every module, so a new fetch written the old way
fails here rather than waiting for a review to notice it.
"""

import ast
import email.message
import io
import pathlib
import urllib.request
import urllib.response

import pytest

from snatch import version

PACKAGE = pathlib.Path(__file__).resolve().parent.parent / "snatch"


def _openers():
    """Every call that opens a URL, as "file:function"."""
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for func in ast.walk(tree):
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for node in ast.walk(func):
                if not isinstance(node, ast.Call):
                    continue
                callee = ast.unparse(node.func)
                if callee.endswith(("urlopen", "OPENER.open")):
                    yield f"{path.relative_to(PACKAGE.parent)}:{func.name}", callee


def test_only_open_https_opens_a_url():
    assert sorted(set(_openers())) == [
        ("snatch/version.py:_open_https", "_HTTPS_OPENER.open")]


def test_a_final_url_off_https_is_refused(monkeypatch):
    class _Downgraded:
        closed = False

        def geturl(self):
            return "http://example.com/thumb.jpg"

        def close(self):
            self.closed = True

    resp = _Downgraded()
    monkeypatch.setattr(version._HTTPS_OPENER, "open", lambda *a, **k: resp)

    with pytest.raises(ValueError):
        version._open_https("https://example.com/thumb.jpg", 5)
    assert resp.closed


def _reply(url, code, location=None):
    headers = email.message.Message()
    if location:
        headers["Location"] = location
    resp = urllib.response.addinfourl(io.BytesIO(b"body"), headers, url, code)
    resp.msg = "Found" if location else "OK"
    return resp


def test_a_redirect_hop_off_https_is_refused(monkeypatch):
    plain_hops = []

    def https_open(_handler, req):
        if req.full_url == "https://example.com/start":
            return _reply(req.full_url, 302, "http://example.com/middle")
        return _reply(req.full_url, 200)

    def http_open(_handler, req):
        plain_hops.append(req.full_url)
        return _reply(req.full_url, 302, "https://example.com/end")

    monkeypatch.setattr(urllib.request.HTTPSHandler, "https_open", https_open)
    monkeypatch.setattr(urllib.request.HTTPHandler, "http_open", http_open)

    with pytest.raises(ValueError):
        version._open_https("https://example.com/start", 5)
    assert plain_hops == []


# ── The scan above only sees urlopen / OPENER.open calls ─────────────
#
# A module could fetch with requests, http.client or a bare opener and the
# first scan would say nothing. This one looks at what is imported and which
# connection classes are named, so the rule holds for the other spellings too
# (SNAT-0114). http.client is allowed only for its exception types, which
# version.py and self_update.py use to name what a failed fetch raises.

_CLIENT_PACKAGES = ("requests", "urllib3", "httpx", "aiohttp")
_CONNECTION_CLASSES = ("HTTPConnection", "HTTPSConnection")


def _network_uses(package=PACKAGE):
    for path in sorted(package.rglob("*.py")):
        rel = str(path.relative_to(package.parent))
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
                names += [f"{node.module}.{alias.name}" for alias in node.names]
            for name in names:
                if name.split(".")[0] in _CLIENT_PACKAGES \
                        or name.startswith("urllib.request"):
                    yield rel, f"import {name.split('.')[0]}"
                    break
            if isinstance(node, (ast.Attribute, ast.Name)):
                tail = node.attr if isinstance(node, ast.Attribute) else node.id
                if tail in _CONNECTION_CLASSES:
                    yield rel, f"uses {tail}"


def test_version_py_fetches_only_through_open_https():
    """The scan below skips version.py, where urllib.request is allowed only
    to build the checked opener and its request."""
    tree = ast.parse((PACKAGE / "version.py").read_text(encoding="utf-8"))
    allowed = ("_open_https", "_HttpsOnlyRedirects", "_HTTPS_OPENER")
    outside = []
    for node in tree.body:
        names = [t.id for t in getattr(node, "targets", [])
                 if isinstance(t, ast.Name)]
        if getattr(node, "name", None) in allowed or set(names) & set(allowed):
            continue
        outside += [ast.unparse(n) for n in ast.walk(node)
                    if isinstance(n, ast.Attribute)
                    and ast.unparse(n).startswith("urllib.request.")]
    assert outside == []


def test_only_version_py_names_a_network_client():
    outside = sorted({(rel, what) for rel, what in _network_uses()
                      if rel != "snatch/version.py"})
    assert outside == [], (
        "fetch through version._open_https instead (STANDARDS.md 5.2):\n  "
        + "\n  ".join(f"{rel}: {what}" for rel, what in outside))


def test_the_network_scan_sees_the_spellings_it_claims_to(tmp_path):
    """Guards the scan: a matcher that matched nothing would pass the test above."""
    assert ("snatch/version.py", "import urllib") in set(_network_uses())
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    for source, expected in [("import requests", "import requests"),
                             ("from urllib.request import urlopen",
                              "import urllib"),
                             ("import http.client as h\nh.HTTPSConnection('x')",
                              "uses HTTPSConnection")]:
        (pkg / "m.py").write_text(source, encoding="utf-8")
        assert expected in {what for _, what in _network_uses(pkg)}, source
