#!/usr/bin/env python3
"""BOTIZIN: isolated verification of tunnel-client v0.0.20 with OAuth discovery off.

The existing binary, supervisor, port 18080, sshd, MCP and ESP32s are untouched.
Downloads a pinned official release and checks SHA256SUMS before running.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

VERSION="v0.0.20"
FILENAME=f"tunnel-client-{VERSION}-linux-arm64.zip"
BASE=f"https://github.com/openai/tunnel-client/releases/download/{VERSION}"
ROOT=Path("/root/botizin-tunnel")
ISOLATED=ROOT/("isolated-"+VERSION)
BINARY=ISOLATED/"tunnel-client"
PROFILE=Path("/root/.config/tunnel-client/botizin-a22.yaml")
KEYFILE=Path("/root/.botizin-tunnel-key")
LOG=ISOLATED/"run.log"
TEST_PORT=18081

def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=1):
            return True
    except OSError:
        return False

def http_ready(port):
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{port}/readyz",timeout=2) as response:
            return response.status
    except urllib.error.HTTPError as e:
        return e.code
    except (OSError,ValueError,urllib.error.URLError):
        return 0

def request(url,timeout=35):
    return urllib.request.urlopen(urllib.request.Request(
        url,headers={"User-Agent":"BOTIZIN-v020-verify/1"}),timeout=timeout)

def checksum_of(text,filename):
    for line in text.splitlines():
        line=line.strip()
        match=re.fullmatch(r"([a-fA-F0-9]{64})\s+\*?(.+)",line)
        if match and match.group(2).strip()==filename:
            return match.group(1).lower()
        match=re.fullmatch(r"SHA256\s*\(([^)]+)\)\s*=\s*([a-fA-F0-9]{64})",line)
        if match and match.group(1)==filename:
            return match.group(2).lower()
    raise ValueError("Pacote nao encontrado no SHA256SUMS oficial")

def download_verified():
    ISOLATED.mkdir(parents=True,exist_ok=True,mode=0o700)
    ISOLATED.chmod(0o700)
    sums=request(BASE+"/SHA256SUMS.txt").read(50000).decode("utf-8")
    expected=checksum_of(sums,FILENAME)
    local=ISOLATED/FILENAME
    temp=ISOLATED/(FILENAME+".part")
    digest=hashlib.sha256()
    if local.is_file():
        with local.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""):
                digest.update(chunk)
    if not local.is_file() or digest.hexdigest()!=expected:
        digest=hashlib.sha256()
        try:
            with request(BASE+"/"+FILENAME,timeout=90) as response, temp.open("wb") as out:
                size=0
                for chunk in iter(lambda:response.read(1024*1024),b""):
                    size+=len(chunk)
                    if size>80*1024*1024:
                        raise ValueError("Arquivo maior que o limite previsto")
                    digest.update(chunk)
                    out.write(chunk)
            if digest.hexdigest()!=expected:
                raise ValueError("SHA256 divergente: download rejeitado")
            os.replace(temp,local)
        finally:
            if temp.exists():
                temp.unlink()
    print("OK: pacote oficial v0.0.20 verificado por SHA256",flush=True)
    with zipfile.ZipFile(local) as zf:
        matches=[v for v in zf.infolist()
                 if not v.is_dir() and Path(v.filename).name=="tunnel-client"]
        if len(matches)!=1 or matches[0].file_size>100*1024*1024:
            raise ValueError("Arquivo interno inesperado; sem instalar")
        with zf.open(matches[0]) as source, BINARY.open("wb") as out:
            for chunk in iter(lambda:source.read(1024*1024),b""):
                out.write(chunk)
    BINARY.chmod(0o700)
    ver=subprocess.run([str(BINARY),"--version"],capture_output=True,text=True,timeout=8)
    if ver.returncode!=0 or "0.0.20" not in ver.stdout+" "+ver.stderr:
        raise ValueError("Binario oficial nao confirmou a versao 0.0.20")
    print("OK: binario separado do cliente atual",flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--keep-if-ready",action="store_true")
    args=ap.parse_args()
    if os.geteuid()!=0 or not ROOT.is_dir():
        return fail("Executar no Debian PRoot do A22")
    if not PROFILE.is_file() or not KEYFILE.is_file():
        return fail("Perfil ou chave local ausente; nada modificado")
    if not (port_open(8022) and port_open(8765)):
        return fail("SSH ou MCP local fora do ar; nao iniciar teste")
    if port_open(TEST_PORT):
        return fail("18081 ocupada; nao criar tunel concorrente")
    key=KEYFILE.read_text(encoding="utf-8").strip()
    if len(key)<30:
        return fail("Chave local invalida; nao iniciar teste")
    try:
        download_verified()
    except (OSError,ValueError,zipfile.BadZipFile,urllib.error.URLError,subprocess.SubprocessError) as e:
        return fail("Erro preparando binario: "+type(e).__name__)
    env=os.environ.copy()
    env["CONTROL_PLANE_API_KEY"]=key
    env["MCP_OAUTH_DISCOVERY"]="disabled"
    env["HEALTH_LISTEN_ADDR"]="127.0.0.1:18081"
    os.umask(0o077)
    with LOG.open("ab") as output:
        proc=subprocess.Popen([str(BINARY),"run","--profile","botizin-a22",
                              "--health.listen-addr","127.0.0.1:18081"],
            cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=output,
            stderr=subprocess.STDOUT,start_new_session=True)
    del key
    print("Teste isolado iniciado na 18081 (MCP_OAUTH_DISCOVERY=disabled)",flush=True)
    last=0
    for _ in range(50):
        if proc.poll() is not None:
            break
        last=http_ready(TEST_PORT)
        if last==200:
            if args.keep_if_ready:
                print("APROVADO: /readyz 18081 HTTP 200. Processo de teste preservado; principal 18080 intocado.",flush=True)
                return 0
            proc.terminate()
            proc.wait(timeout=10)
            print("APROVADO: /readyz 18081 HTTP 200. Teste encerrado.",flush=True)
            return 0
        time.sleep(2)
    if proc.poll() is None:
        proc.terminate()
        try:proc.wait(timeout=12)
        except subprocess.TimeoutExpired:
            print("ATENCAO: processo de teste nao encerrou; verificar 18081; principal intocado.",flush=True)
            return 2
    return fail("Teste nao ficou pronto (ultimo /readyz="+str(last)+"); log privado: "+str(LOG))

def fail(message):
    print("PARADO COM SEGURANCA: "+message,flush=True)
    return 2

if __name__=="__main__":
    sys.exit(main())
