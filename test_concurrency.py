#!/usr/bin/env python3
"""Regression tests for upload reservations and SHA-256 integrity."""
import hashlib
import http.client
import json
import socket
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import perekin

def wait_for(predicate, seconds=3):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        if predicate(): return
        time.sleep(0.01)
    raise AssertionError("timed out waiting for server state")

def main():
    with tempfile.TemporaryDirectory() as temp, patch.object(perekin,"MAX_TOTAL",10):
        folder=Path(temp)
        server=perekin.LimitedHTTPServer(("127.0.0.1",0),perekin.make_handler(folder,"test-token"))
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        host,port=server.server_address
        base=f"http://{host}:{port}/test-token/"
        def req(path,data=None,sha=None):
            headers={"Content-Type":"application/octet-stream"}
            if data is not None: headers["X-Content-SHA256"]=sha if sha is not None else hashlib.sha256(data).hexdigest()
            try:
                with urlopen(Request(base+path,data=data,headers=headers),timeout=2) as res:
                    return res.status,res.read(),res.headers
            except HTTPError as e:
                with e: return e.code,e.read(),e.headers
        def start(name,size,first):
            sock=socket.create_connection((host,port),timeout=2)
            sock.sendall((f"POST /test-token/api/upload?name={name} HTTP/1.0\r\n"
                          f"Host: {host}\r\nContent-Type: application/octet-stream\r\n"
                          f"X-Content-SHA256: {hashlib.sha256(b'abcdefgh').hexdigest()}\r\nContent-Length: {size}\r\n\r\n").encode()+first)
            wait_for(lambda:any(folder.glob(".upload-*")))
            return sock
        try:
            # Slow upload remains unfinished while another client lists and writes.
            slow=start("slow.bin",8,b"a")
            try:
                assert json.loads(req("api/files")[1])==[]
                assert req("api/upload?name=slow.bin",b"x")[0]==409
                other=b"xy"; other_hash=hashlib.sha256(other).hexdigest()
                code,body,_=req("api/upload?name=other.bin",other,other_hash)
                assert code==201 and json.loads(body)["sha256"]==other_hash
                assert req("api/upload?name=over.bin",b"z")[0]==507
                assert req("download/other.bin")[1]==other
                slow.sendall(b"bcdefgh")
                response=http.client.HTTPResponse(slow);response.begin()
                assert response.status==201
                assert json.loads(response.read())["sha256"]==hashlib.sha256(b"abcdefgh").hexdigest()
                response.close()
            finally: slow.close()
            assert (folder/"slow.bin").read_bytes()==b"abcdefgh"
            assert len(list(folder.glob(".upload-*")))==0
            status,data,headers=req("download/slow.bin")
            assert status==200 and data==b"abcdefgh"
            assert headers["X-Content-SHA256"]==hashlib.sha256(data).hexdigest()
            print("PASS — slow upload does not block list, download or independent upload; pending names and quota enforced")
            (folder/"slow.bin").unlink();(folder/"other.bin").unlink()
            # Mismatch must not publish the file; release name and quota.
            assert req("api/upload?name=bad.bin",b"bad","0"*64)[0]==422
            assert not (folder/"bad.bin").exists()
            assert req("api/upload?name=bad.bin",b"bad","not-a-hash")[0]==400
            assert req("api/upload?name=bad.bin",b"bad",hashlib.sha256(b"bad").hexdigest())[0]==201
            (folder/"bad.bin").unlink()
            # Disconnected partial upload frees reservation.
            aborted=start("abort.bin",10,b"a");aborted.close()
            wait_for(lambda:not any(folder.glob(".upload-*")))
            def retry():
                code,_,_=req("api/upload?name=abort.bin",b"0123456789")
                if code==409:return False
                assert code==201,code
                return True
            wait_for(retry)
            assert (folder/"abort.bin").read_bytes()==b"0123456789"
            (folder/"abort.bin").unlink()
            print("PASS — SHA-256 mismatch rejected and disconnected upload releases quota and name")
            # Bound whole body lifetime (not only per-read idle timeout).
            with patch.object(perekin,"BODY_TIMEOUT",0.30),patch.object(perekin,"IO_TIMEOUT",0.20):
                drip=start("drip.bin",10,b"a")
                try:
                    for _ in range(5):
                        time.sleep(0.09)
                        try: drip.sendall(b"x")
                        except OSError: break
                    response=http.client.HTTPResponse(drip);response.begin()
                    assert response.status==408
                    response.read();response.close()
                finally: drip.close()
                wait_for(lambda:not any(folder.glob(".upload-*")))
                assert not (folder/"drip.bin").exists()
            print("PASS — total upload deadline releases temporary file")
            # A client sending incomplete headers must release its connection slot.
            with patch.object(perekin,"HEADER_TIMEOUT",0.30),patch.object(perekin,"IO_TIMEOUT",2):
                with socket.create_connection((host,port),timeout=2) as trickle:
                    trickle.sendall(b"GET /test-token/api/files HTTP/1.0\r\nX-Slow: ")
                    for _ in range(5):
                        time.sleep(0.09)
                        try: trickle.sendall(b"x")
                        except OSError: break
                    try:
                        assert trickle.recv(1)==b""
                    except ConnectionResetError:
                        pass
                assert req("api/files")[0]==200
            print("PASS — incomplete headers cannot hold a connection indefinitely")
            # A zero transfer budget must stop before sending file bytes.
            (folder/"deadline.bin").write_bytes(b"deadline")
            with patch.object(perekin,"DOWNLOAD_TIMEOUT",0):
                with urlopen(base+"download/deadline.bin",timeout=2) as response:
                    assert response.status==200
                    try:
                        response.read()
                    except http.client.IncompleteRead as exc:
                        assert exc.partial==b""
                    else:
                        raise AssertionError("expired download completed")
            assert req("download/deadline.bin")[1]==b"deadline"
            print("PASS — expired download stops and subsequent download succeeds")
        finally:
            server.shutdown();server.server_close();t.join(timeout=3)

def test_crash_recovery():
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        original=folder/"keep.bin"
        original.write_bytes(b"original")
        staging,fd=perekin.acquire_upload_storage(folder)
        try:
            try:
                _,other=perekin.acquire_upload_storage(folder)
            except BlockingIOError:
                pass
            else:
                os.close(other)
                raise AssertionError("second storage lock acquired")
        finally:
            os.close(fd)
        link=staging/".upload-abcdefgh"
        link.symlink_to(original)
        unknown=staging/"unknown.txt"
        unknown.write_bytes(b"keep")
        script=("import os,sys,perekin; from pathlib import Path; "
                "p,fd=perekin.acquire_upload_storage(Path(sys.argv[1])); "
                "(p/'.upload-12345678').write_bytes(b'partial'); os._exit(23)")
        child=subprocess.run([sys.executable,"-c",script,str(folder)],timeout=10)
        assert child.returncode==23
        assert (staging/".upload-12345678").exists()
        _,fd=perekin.acquire_upload_storage(folder)
        try:
            assert not (staging/".upload-12345678").exists()
            assert original.read_bytes()==b"original"
            assert link.is_symlink()
            assert unknown.read_bytes()==b"keep"
        finally:
            os.close(fd)
        print("PASS — crash recovery, exclusive storage lock and preservation of unrelated files")

if __name__=="__main__":
    test_crash_recovery()
    main()
