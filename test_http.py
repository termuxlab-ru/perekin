#!/usr/bin/env python3
"""Интеграционный тест сервера; запускается в изолированной временной папке."""
from http.server import ThreadingHTTPServer
import hashlib
import ssl
import subprocess
from perekin import LimitedHTTPServer
import json
import os
from unittest.mock import patch
from pathlib import Path
import tempfile
import threading
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from perekin import make_handler, publish_upload

def main():
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(folder,"test-token"))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        host=f"http://127.0.0.1:{server.server_address[1]}/"
        base=host+"test-token/"
        def request(path, data=None, typ="application/octet-stream"):
            return urlopen(Request(base+path,data=data,headers={"Content-Type":typ, **({"X-Content-SHA256":hashlib.sha256(data).hexdigest()} if data is not None else {})}),timeout=5)
        def expect_error(path, code, data=None, typ="application/octet-stream",root=False):
            try:
                urlopen(Request((host if root else base)+path,data=data,headers={"Content-Type":typ, **({"X-Content-SHA256":hashlib.sha256(data).hexdigest()} if data is not None else {})}),timeout=5)
                raise AssertionError(f"expected {code}: {path}")
            except HTTPError as e: assert e.code==code,(e.code,code,path)
        try:
            assert "Перекинь" in request("").read().decode()
            assert json.load(request("api/files"))==[]
            expect_error("invalid/api/files",404,root=True)
            expect_error("api/upload?name="+quote("../bad"),400,b"no")
            expect_error("api/upload?name="+quote("wrong.txt"),415,b"no","text/plain")
            expect_missing = Request(base+"api/upload?name=missing.txt",data=b"x",headers={"Content-Type":"application/octet-stream"})
            try:
                urlopen(expect_missing,timeout=5)
                raise AssertionError("missing checksum accepted")
            except HTTPError as e: assert e.code==400
            original="Termux Lab — локальная передача.\n".encode()
            name="Пример.txt"
            path="api/upload?name="+quote(name)
            with request(path,original) as res: assert res.status==201
            assert json.load(request("api/files"))==[{"name":name,"size":len(original)}]
            with request("download/"+quote(name)) as res:
                assert res.read()==original
                assert res.headers["Content-Disposition"].startswith("attachment;")
            assert (folder/name).read_bytes()==original
            expect_error(path,409,b"replace")
            expect_error("download/"+quote("../bad"),404)
            assert (folder/name).read_bytes()==original
            # A zero-byte file is valid; secrets and unrelated symlinks are not shared.
            assert request("api/upload?name=empty.txt",b"").status==201
            (folder/".private").write_text("hidden")
            (folder/"link.txt").symlink_to(folder/name)
            assert {x["name"] for x in json.load(request("api/files"))}=={name,"empty.txt"}
            expect_error("download/link.txt",404)
            expect_error("download/.private",404)
            print("PASS — upload/download exact bytes, file listing, empty file, invalid token, path traversal, overwrite, type rejection, hidden file and symlink protection.")
        finally:
            server.shutdown();server.server_close();t.join(timeout=3)
def test_atomic_publication():
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        source=folder/".upload"
        target=folder/"existing"
        new=folder/"new"
        source.write_bytes(b"new")
        target.write_bytes(b"old")
        try:
            publish_upload(source,target)
        except FileExistsError:
            pass
        else:
            raise AssertionError("existing file overwritten")
        assert target.read_bytes()==b"old"
        with patch.object(os,"link",None,create=True):
            try:
                publish_upload(source,target)
            except FileExistsError:
                pass
            else:
                raise AssertionError("renameat2 overwrote existing file")
            assert target.read_bytes()==b"old"
            assert source.read_bytes()==b"new"
            with patch("ctypes.CDLL",return_value=object()):
                try:
                    publish_upload(source,new)
                except OSError:
                    pass
                else:
                    raise AssertionError("unsafe publication accepted")
                assert not new.exists() and source.read_bytes()==b"new"
            publish_upload(source,new)
            assert new.read_bytes()==b"new" and not source.exists()
    print("PASS — atomic publication, collision protection and fail-closed storage")


def test_https():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp); folder=root/"shared"; folder.mkdir()
        cert=root/"cert.pem"; key=root/"key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes",
                        "-days","1","-subj","/CN=localhost","-addext",
                        "subjectAltName=IP:127.0.0.1","-keyout",str(key),
                        "-out",str(cert)],check=True,stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,timeout=30)
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version=ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(str(cert),str(key))
        client=ssl.create_default_context(cafile=str(cert))
        server=LimitedHTTPServer(("127.0.0.1",0),make_handler(folder,"tls-test"),tls_context=tls)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f"https://127.0.0.1:{server.server_address[1]}/tls-test/"
        data=b"verified HTTPS transfer"; digest=hashlib.sha256(data).hexdigest()
        try:
            request=Request(base+"api/upload?name=tls.bin",data=data,headers={
                "Content-Type":"application/octet-stream","X-Content-SHA256":digest})
            with urlopen(request,context=client,timeout=5) as response:
                assert response.status==201
            with urlopen(base+"download/tls.bin",context=client,timeout=5) as response:
                assert response.read()==data
                assert response.headers["X-Content-SHA256"]==digest
            assert (folder/"tls.bin").read_bytes()==data
            print("PASS — trusted TLS certificate and HTTPS upload/download integrity")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=="__main__":
    main()
    test_atomic_publication()
    test_https()
