import pytest
import httpx

from main import create_app


pytestmark = pytest.mark.anyio


@pytest.fixture
async def app_instance(tmp_path):
    db_path = tmp_path / "test_blog.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    app = create_app(database_url=database_url, secret_key="test-secret")
    await app.router.startup()
    try:
        yield app
    finally:
        await app.router.shutdown()


def _extract_csrf(html: str) -> str:
    import re

    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert m, "csrf_token not found"
    return m.group(1)


async def test_homepage_ok(app_instance):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_instance), base_url="http://test") as client:
        resp = await client.get("/")
    assert resp.status_code == 200
    assert "你好，世界" in resp.text


async def test_post_ok(app_instance):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_instance), base_url="http://test") as client:
        resp = await client.get("/post/hello-world")
    assert resp.status_code == 200
    assert "欢迎来到你的博客" in resp.text


async def test_404_template(app_instance):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_instance), base_url="http://test") as client:
        resp = await client.get("/post/does-not-exist")
    assert resp.status_code == 404
    assert "页面不存在" in resp.text


async def test_register_login_create_post(app_instance):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app_instance), base_url="http://test") as client:
        r = await client.get("/register")
        csrf = _extract_csrf(r.text)
        r = await client.post("/register", data={"username": "alice", "password": "pw123", "csrf_token": csrf}, follow_redirects=True)
        assert r.status_code == 200
        assert "你好，alice" in r.text

        r = await client.post("/logout", data={"csrf_token": csrf}, follow_redirects=True)
        assert r.status_code == 200

        long_password = "a" * 100
        r = await client.get("/register")
        csrf = _extract_csrf(r.text)
        r = await client.post(
            "/register",
            data={"username": "bob", "password": long_password, "csrf_token": csrf},
            follow_redirects=True,
        )
        assert r.status_code == 200
        assert "你好，bob" in r.text

        r = await client.get("/admin/new")
        assert r.status_code == 200
        csrf = _extract_csrf(r.text)
        r = await client.post(
            "/admin/new",
            data={
                "title": "我的新文章",
                "slug": "my-post",
                "summary": "摘要",
                "content_md": "# 标题\n\n内容",
                "csrf_token": csrf,
            },
            follow_redirects=True,
        )
        assert r.status_code == 200
        assert "我的新文章" in r.text

