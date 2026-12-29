import io
import os
from pathlib import Path
import shutil
import subprocess
from urllib.parse import urlsplit, unquote

import pytest
from dotenv import dotenv_values
from app.db.config import storage_url
from scan_repo_secrets import inspect, scan
from storage_env import prepare

ROOT = Path(__file__).resolve().parents[2]


def test_new_and_second_run(tmp_path, capsys):
    shutil.copy(ROOT / ".env.example", tmp_path)
    assert not prepare(tmp_path, new=True)
    file = tmp_path / ".env"
    cfg = dotenv_values(file)
    uri = urlsplit(storage_url(cfg))
    assert uri.password == cfg["POSTGRES_PASSWORD"] and len(uri.password) >= 40
    assert uri.hostname == "127.0.0.1" and uri.username == cfg["POSTGRES_USER"]
    if os.name != "nt":
        assert file.stat().st_mode & 0o077 == 0
    saved = file.read_bytes()
    assert not prepare(tmp_path)
    with pytest.raises(ValueError):
        prepare(tmp_path, new=True)
    assert file.read_bytes() == saved and uri.password not in capsys.readouterr().out


def test_upgrade_preserves_and_reuses(tmp_path, capsys):
    secret = os.urandom(8).hex()
    file = tmp_path / ".env"
    prefix = b"# existing user config\r\nVOICE_BARGE_IN=true\r\n"
    file.write_bytes(prefix + ("DATABASE_URL=postgresql://rexy:" + secret + "@127.0.0.1:5432/rexy\r\n").encode())
    assert prepare(tmp_path)
    env = dotenv_values(file)
    assert file.read_bytes().startswith(prefix)
    assert env["POSTGRES_PASSWORD"] == secret and env["DATABASE_URL"] == ""
    assert urlsplit(storage_url(env)).password == secret
    assert secret not in capsys.readouterr().out


def test_storage_url_encoding():
    value = "a@/?:# %"
    split = urlsplit(storage_url({"POSTGRES_PASSWORD":value}))
    assert split.hostname=="127.0.0.1" and unquote(split.password)==value
    local = "postgresql://127.0.0.1:5678/test"
    assert storage_url({"DATABASE_URL":local})==local


@pytest.mark.parametrize("settings",[
    "DATABASE_URL=postgresql://rexy@elsewhere.test/rexy",
    "POSTGRES_PASSWORD=\n",
    "export POSTGRES_DB=other",
    "DATABASE_URL=\nDATABASE_URL=",
    "DATABASE_URL=postgresql://rexy@localhost:5555/rexy",
    "DATABASE_URL=postgresql://rexy@127.0.0.1/rexy?host=other",
])
def test_custom_and_ambiguous_no_write(tmp_path, settings):
    env = tmp_path/".env"
    env.write_bytes(settings.encode())
    with pytest.raises(ValueError):
        prepare(tmp_path)
    assert env.read_bytes() == settings.encode()


def test_compose_contract():
    compose = (ROOT/"docker-compose.yml").read_text()
    assert compose.count('ports: ["127.0.0.1:') == compose.count("ports:") == 2 and "network_mode: host" in compose
    assert "POSTGRES_PASSWORD:?" in compose and "psql -w" in compose
    assert not dotenv_values(ROOT/".env.example")["POSTGRES_PASSWORD"]
    for raw in [b"POSTGRES_PASSWORD: " + os.urandom(4).hex().encode(),
                b"postgresql://user:" + os.urandom(3).hex().encode() + b"@localhost/rexy"]:
        assert inspect(io.BytesIO(raw)) == "embedded storage credential"


@pytest.mark.skipif(not shutil.which("git"),reason="Git required")
def test_history_deleted_renamed_and_message(tmp_path,capsys):
    def git(*args):
        subprocess.run(["git","-c","user.name=Test","-c","user.email=qa@example.test",
                        *args],cwd=tmp_path,check=True,capture_output=True)
    git("init","-q")
    name=tmp_path/"ok.txt"
    name.write_text("ok")
    git("add","ok.txt")
    git("commit","-qm","base")
    assert scan(tmp_path,history=True)==0
    git("mv","ok.txt","old.wav")
    secret=os.urandom(18).hex()
    git("commit","-qm","api_key="+secret)
    git("mv","old.wav","ok.txt")
    name.write_text("A"*131064+"\napi_key="+secret)
    git("commit","-qam","rename")
    name.write_text("clean")
    git("commit","-qam","clean")
    assert scan(tmp_path)==0 and scan(tmp_path,history=True)==1
    stdout=capsys.readouterr().out
    assert "historical private path" in stdout and stdout.count("historical literal credential")>=2
    assert secret not in stdout


def test_no_history_pass_for_source_export(tmp_path):
    assert scan(tmp_path,history=True)==1
