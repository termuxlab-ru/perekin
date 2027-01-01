#!/usr/bin/env python3
"""Optional browser regression: two independent contexts, one local host.

Install test-only dependencies: python -m pip install playwright
python -m playwright install chromium
"""
import hashlib
import json
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from perekin import LimitedHTTPServer, make_handler

def main():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp);shared=root/"shared";shared.mkdir()
        original=root/"sample.bin";original.write_bytes(bytes(range(256))*204800)
        digest=hashlib.sha256(original.read_bytes()).hexdigest()
        server=LimitedHTTPServer(("127.0.0.1",0),make_handler(shared,"browser-test"))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_address[1]}/browser-test/"
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=True)
                sender=browser.new_context()
                receiver=browser.new_context(accept_downloads=True)
                # Exercise the fallback used on plain-HTTP Wi-Fi origins.
                for context in (sender,receiver):
                    context.add_init_script("Object.defineProperty(window.crypto,'subtle',{value:undefined});")
                page=sender.new_page();page.goto(url)
                page.evaluate("""() => { const original=Blob.prototype.arrayBuffer; window.maxHashRead=0; Blob.prototype.arrayBuffer=function(){window.maxHashRead=Math.max(window.maxHashRead,this.size);return original.call(this)} }""")
                def memory_snapshot(page, label):
                    session=page.context.new_cdp_session(page)
                    try:
                        usage=session.send("Runtime.getHeapUsage")
                        print("MEMORY "+json.dumps({"phase":label,**usage}),flush=True)
                    finally:
                        session.detach()
                print(f"MEMORY_TEST_FILE_BYTES {original.stat().st_size}",flush=True)
                memory_snapshot(page,"upload_before")
                page.locator("#picker").set_input_files(original)
                expect(page.locator("#status")).to_contain_text("передано и проверено SHA-256: 1",timeout=180000)
                expect(page.locator(".hash")).to_contain_text(digest)
                assert page.evaluate("window.maxHashRead")==1048576
                print("PASS — maximum explicit upload hash read: 1 MiB")
                memory_snapshot(page,"upload_after")
                other=receiver.new_page();other.goto(url)
                memory_snapshot(other,"download_before")
                with other.expect_download(timeout=180000) as info:
                    other.get_by_role("link",name="Скачать").click()
                download=info.value
                dest=root/"received.bin";download.save_as(dest)
                expect(other.locator("#status")).to_contain_text("SHA-256 совпадает")
                expect(other.locator(".hash")).to_contain_text(digest)
                assert hashlib.sha256(dest.read_bytes()).hexdigest()==digest
                assert dest.read_bytes()==original.read_bytes()
                memory_snapshot(other,"download_after")
                browser.close()
            print("PASS — two isolated browser contexts on one host; upload, download, SHA-256")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=3)

if __name__=="__main__":main()
