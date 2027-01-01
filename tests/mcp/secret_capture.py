"""Screenshot and evaluate stay off only while a filled secret field is still present."""
import asyncio, base64, secrets, sys, tempfile, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import mcp

BIN = str(Path(sys.argv[1]).resolve())
PASS = secrets.token_hex(18)
HOME = """<!doctype html><meta charset=utf-8><title>Secret field</title>
<h1>Sign in</h1>
<label for=token>Token</label><input id=token>
<button id=clear type=button onclick="document.querySelector('#token').value=''">Clear</button>
<a id=away href="/away">Away</a>
<a id=hash href="#here">Hash</a>
<p id=here>Same document</p>"""
AWAY = """<!doctype html><meta charset=utf-8><title>Away</title>
<h1>Left the form</h1>
<p>No credential is on this page.</p>"""


class Pages(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = AWAY if urllib.parse.urlparse(self.path).path == "/away" else HOME
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def png_of(result):
    return base64.b64decode(result.content[1].data)


async def session(base):
    server = mcp.StdioServerParameters(
        command=BIN,
        args=["mcp", "--allow-private-networks", "--secret", "SHOP_PASSWORD=" + base],
        env={"SHOP_PASSWORD": PASS},
    )
    async with mcp.Client(server, read_timeout_seconds=15) as client:
        async def call(tool, fail=False, **args):
            result = await client.call_tool(tool, args)
            text = result.content[0].text
            assert result.is_error == fail, (tool, text[:200])
            assert PASS not in str(result), tool
            return result

        await call("goto", url=base + "/")
        await call("fill", selector="#token", secret="SHOP_PASSWORD")
        await call("screenshot", fail=True)
        await call("evaluate", expression="document.body.innerText", fail=True)

        await call("goto", url=base + "/#here")
        await call("screenshot", fail=True)
        await call("evaluate", expression="document.querySelector('#token').value", fail=True)

        await call("goto", url=base + "/away")
        shown = await call("markdown")
        assert "Left the form" in shown.content[0].text
        assert PASS not in shown.content[0].text
        shot = await call("screenshot")
        raw = png_of(shot)
        assert raw.startswith(b"\x89PNG")
        assert PASS.encode() not in raw
        recovered = await call(
            "evaluate",
            expression="JSON.stringify({text:document.body.innerText,inputs:[...document.querySelectorAll('input')].map(i=>i.value),state:history.state})",
        )
        body = recovered.content[0].text
        assert "Left the form" in body
        assert PASS not in body

        await call("goto", url=base + "/")
        await call("fill", selector="#token", secret="SHOP_PASSWORD")
        await call("screenshot", fail=True)
        await call("evaluate", expression="document.body.innerText", fail=True)
        await call("click", selector="#clear")
        cleared = await call("screenshot")
        assert png_of(cleared).startswith(b"\x89PNG")
        again = await call("evaluate", expression="document.querySelector('#token').value")
        assert PASS not in again.content[0].text
        print("secret capture released after navigation and after clear", flush=True)


with ThreadingHTTPServer(("127.0.0.1", 0), Pages) as http:
    thread = threading.Thread(target=http.serve_forever)
    thread.start()
    try:
        with tempfile.TemporaryDirectory():
            asyncio.run(session("http://127.0.0.1:" + str(http.server_port)))
    finally:
        http.shutdown()
        thread.join()
