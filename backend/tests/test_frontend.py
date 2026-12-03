from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import add_security_headers, mount_frontend


def _site(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app</html>")
    (tmp_path / "assets" / "main-abc123.js").write_text("console.log(1)")
    (tmp_path / "favicon.svg").write_text("<svg/>")
    (tmp_path.parent / "secret.txt").write_text("do not serve")
    app = FastAPI()
    add_security_headers(app, https=True)

    @app.get("/api/ping")
    def ping():
        return {"ok": True}

    assert mount_frontend(app, tmp_path)
    return TestClient(app)


def test_serves_index_for_app_routes(tmp_path):
    c = _site(tmp_path)
    for path in ("/", "/allocate", "/timetables/classroom/3"):
        r = c.get(path)
        assert r.status_code == 200
        assert r.text == "<html>app</html>"
        assert r.headers["cache-control"] == "no-cache"


def test_serves_assets_and_root_files(tmp_path):
    c = _site(tmp_path)
    r = c.get("/assets/main-abc123.js")
    assert r.status_code == 200
    assert "immutable" in r.headers["cache-control"]
    assert c.get("/favicon.svg").text == "<svg/>"


def test_api_routes_win_and_unknown_api_is_404(tmp_path):
    c = _site(tmp_path)
    assert c.get("/api/ping").json() == {"ok": True}
    assert c.get("/api/nope").status_code == 404


def test_no_path_traversal(tmp_path):
    c = _site(tmp_path)
    r = c.get("/..%2fsecret.txt")
    assert "do not serve" not in r.text


def test_security_headers(tmp_path):
    c = _site(tmp_path)
    r = c.get("/")
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["strict-transport-security"].startswith("max-age=")


def test_no_build_means_not_mounted(tmp_path):
    assert mount_frontend(FastAPI(), tmp_path) is False


def test_head_request_on_page(tmp_path):
    c = _site(tmp_path)
    assert c.head("/allocate").status_code == 200
