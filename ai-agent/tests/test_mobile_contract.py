"""O TypeScript de produção chama FastAPI por HTTP real, com somente a LLM substituída."""
import os
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from syncmed_agent.agent import Agent
from syncmed_agent.config import Settings
from syncmed_agent.main import create_app
from test_agent import Index, LLM, tool, final


def test_mobile_http_contract():
    node = shutil.which("node")
    front = Path(__file__).resolve().parents[2] / "front"
    if not node or not (front / "node_modules/typescript").exists():
        pytest.skip("Node e dependências do front são necessários para integração HTTP.")
    app = create_app(Settings(), Agent(Index(), LLM([tool(), final(), tool(), final()])))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 30
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server.started
        env = {**os.environ, "SYNCMED_TEST_AGENT_URL": f"http://127.0.0.1:{port}"}
        result = subprocess.run([node, "--test", "tests/assistente.cjs"], cwd=front, env=env,
                                capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()
