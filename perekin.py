#!/usr/bin/env python3
"""Перекинь — локальный обмен файлами. Python 3.9+, стандартная библиотека."""
import argparse
import errno
import hmac
import hashlib
import ipaddress
import re
import time
import json
import os
import secrets
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

PAGE = r"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Перекинь • Termux Lab</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101719;color:#edf5ef;font-family:system-ui,-apple-system,sans-serif}
main{width:min(730px,100%);margin:auto;padding:28px 20px 36px}header{display:flex;justify-content:space-between;align-items:center;margin-bottom:42px}
.brand{font-size:15px;letter-spacing:.04em;font-weight:800;display:flex;gap:10px;align-items:center}.logo{background:#b4fa7e;color:#152019;border-radius:12px;padding:8px;font-size:19px;line-height:1}.pill{font-size:12px;color:#b4fa7e;display:flex;align-items:center;gap:7px}.dot{width:7px;height:7px;border-radius:9px;background:#b4fa7e;box-shadow:0 0 14px #b4fa7e}
h1{font-size:clamp(42px,8vw,68px);letter-spacing:-.07em;margin:0 0 8px;line-height:.98}h1 em{font-style:normal;color:#b4fa7e}p{color:#a5b9b1;line-height:1.55;margin:9px 0 24px;font-size:15px}h2{font-size:18px;margin:0}
.drop{width:100%;border:1.5px dashed #648470;background:#182823;border-radius:20px;min-height:180px;padding:24px;display:grid;place-items:center;text-align:center;cursor:pointer;transition:background .15s}.drop:hover,.drop.over{background:#244534;border-color:#b4fa7e}.upload-icon{font-size:30px;background:#b4fa7e;color:#152019;border-radius:13px;width:50px;height:50px;display:grid;place-items:center;margin:auto auto 12px}.drop strong{font-size:18px}.drop small{display:block;color:#a8bcb2;margin-top:8px}
.status{min-height:26px;margin:12px 0 19px;font-size:14px;color:#b4fa7e}.status.bad{color:#ffb5a9}.section{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}.count{font-size:13px;color:#a8bcb2}.files{display:grid;gap:8px}.file{border:1px solid #334744;background:#192321;padding:13px 15px;min-height:65px;border-radius:13px;display:flex;align-items:center;gap:13px}.file .icon{width:36px;height:36px;border-radius:9px;background:#2c4035;display:grid;place-items:center;color:#b4fa7e;font-weight:bold}.name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:650;font-size:14px}.meta{color:#a8bcb2;font-size:12px;margin-top:3px}.hash{font-size:11px;overflow-wrap:anywhere;user-select:all;color:#a8bcb2;margin-top:4px}.details{flex:1;min-width:0}a.download{background:#b4fa7e;border-radius:10px;color:#152019;text-decoration:none;font-size:13px;font-weight:800;padding:11px 15px}a.download:hover{background:#d6ffb5}.empty{padding:18px;color:#a8bcb2;text-align:center;border:1px solid #334744;border-radius:13px}
footer{font-size:12px;color:#a8bcb2;margin-top:25px;line-height:1.6}button{font:inherit;color:inherit;background:transparent;border:0;padding:0}
</style></head>
<body><main><header><div class="brand"><span class="logo">↔</span> TERMUX LAB</div><div class="pill"><span class="dot"></span> Локальная сессия</div></header>
<h1>Пере<em>кинь.</em></h1><p>Обменивайтесь файлами в одной сети Wi-Fi. Без облака и аккаунтов.</p>
<button type="button" class="drop" id="drop"><span><span class="upload-icon">↑</span><strong>Выберите или перетащите файл</strong><small>До 50 МиБ на файл • проверка SHA-256</small></span></button>
<input type="file" id="picker" hidden multiple><div class="status" id="status" role="status" aria-live="polite"></div>
<div class="section"><h2>Файлы для обмена</h2><span class="count" id="count"></span></div><div class="files" id="files"></div>
<footer>Ссылка действует, пока работает сервер. Используйте доверенную локальную сеть. HTTP не шифруется; HTTPS требует доверенного сертификата.</footer></main>
<script>
const status=document.querySelector('#status'), picker=document.querySelector('#picker'),drop=document.querySelector('#drop'),files=document.querySelector('#files');
const base=location.pathname.endsWith('/')?location.pathname:location.pathname+'/';
let busy=false;
const hashes=new Map();
// SHA-256 fallback for plain HTTP LAN addresses, where Web Crypto may not be
// available. Constants and operations follow FIPS 180-4; no external libraries.
function sha256State(){
  const k=new Uint32Array([0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
  const h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
  const w=new Uint32Array(64), rotr=(x,n)=>(x>>>n)|(x<<(32-n));
  function block(b,off){
    for(let i=0;i<16;i++){const j=off+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3]}
    for(let i=16;i<64;i++){const a=w[i-15],z=w[i-2];w[i]=(w[i-16]+(rotr(a,7)^rotr(a,18)^(a>>>3))+w[i-7]+(rotr(z,17)^rotr(z,19)^(z>>>10)))>>>0}
    let [a,b0,c,d,e,f,g,j]=h;
    for(let i=0;i<64;i++){const t1=(j+(rotr(e,6)^rotr(e,11)^rotr(e,25))+((e&f)^(~e&g))+k[i]+w[i])>>>0,t2=((rotr(a,2)^rotr(a,13)^rotr(a,22))+((a&b0)^(a&c)^(b0&c)))>>>0;j=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b0;b0=a;a=(t1+t2)>>>0}
    h[0]+=a;h[1]+=b0;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=j;
  }
  let total=0, used=0;
  const pending=new Uint8Array(64);
  return {
    update(input){
      const bytes=new Uint8Array(input);total+=bytes.length;
      let i=0;
      if(used){
        const n=Math.min(64-used,bytes.length);
        pending.set(bytes.subarray(0,n),used);used+=n;i=n;
        if(used===64){block(pending,0);used=0}
      }
      for(;i+64<=bytes.length;i+=64)block(bytes,i);
      if(i<bytes.length){pending.set(bytes.subarray(i),0);used=bytes.length-i}
    },
    finish(){
      const tail=new Uint8Array(used<56?64:128);
      tail.set(pending.subarray(0,used));tail[used]=128;
      const len=total*8,tv=new DataView(tail.buffer);
      tv.setUint32(tail.length-8,Math.floor(len/4294967296));
      tv.setUint32(tail.length-4,len>>>0);
      for(let i=0;i<tail.length;i+=64)block(tail,i);
      return Array.from(h,x=>x.toString(16).padStart(8,'0')).join('');
    }
  };
}
function sha256Fallback(input){
  const state=sha256State();state.update(input);return state.finish();
}
async function sha256File(file){
  const state=sha256State(),chunk=1024*1024;
  for(let i=0;i<file.size;i+=chunk){
    state.update(await file.slice(i,i+chunk).arrayBuffer());
    await new Promise(resolve=>setTimeout(resolve,0));
  }
  return state.finish();
}
async function sha256(buffer){
  if(window.crypto&&window.crypto.subtle){
    const hash=await window.crypto.subtle.digest('SHA-256',buffer);
    return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
  }
  return sha256Fallback(buffer);
}
function setStatus(s,bad=false){status.textContent=s;status.classList.toggle('bad',bad)}
function format(n){return n<1024?n+' Б':n<1048576?(n/1024).toFixed(1)+' КиБ':(n/1048576).toFixed(1)+' МиБ'}
async function refresh(){try{const r=await fetch(base+'api/files',{cache:'no-store'});if(!r.ok)throw Error('Сервер недоступен');const list=await r.json();files.replaceChildren();document.querySelector('#count').textContent=list.length+' шт.';if(!list.length){const e=document.createElement('div');e.className='empty';e.textContent='Пока пусто. Добавьте первый файл.';files.append(e)}for(const item of list){const row=document.createElement('div');row.className='file'; const ic=document.createElement('div');ic.className='icon';ic.textContent='↓';const details=document.createElement('div');details.className='details';const name=document.createElement('div');name.className='name';name.textContent=item.name;const meta=document.createElement('div');meta.className='meta';meta.textContent=format(item.size);details.append(name,meta);if(hashes.has(item.name)){const hash=document.createElement('div');hash.className='hash';hash.textContent='SHA-256: '+hashes.get(item.name);details.append(hash)}const a=document.createElement('a');a.className='download';a.textContent='Скачать';a.href=base+'download/'+encodeURIComponent(item.name);if(item.size<=52428800){a.onclick=e=>{e.preventDefault();download(item,a.href)}}row.append(ic,details,a);files.append(row)}}catch(e){setStatus(e.message,true)}}
async function download(item,url){
  if(busy)return;busy=true;drop.disabled=true;
  try{
    setStatus('Скачивание и проверка: '+item.name);
    const r=await fetch(url,{cache:'no-store'});if(!r.ok)throw Error('Ошибка скачивания');
    const expected=r.headers.get('X-Content-SHA256');if(!expected||!(/^[a-f0-9]{64}$/.test(expected)))throw Error('Сервер не вернул SHA-256');
    const state=sha256State(),parts=[];let received=0;
    if(!r.body)throw Error('Поток скачивания недоступен');
    const reader=r.body.getReader();
    try{
      while(true){
        const {done,value}=await reader.read();if(done)break;
        received+=value.byteLength;
        if(received>item.size||received>52428800)throw Error('Превышен ожидаемый размер файла');
        state.update(value);parts.push(value);
      }
    }finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
    const computed=state.finish();
    if(received!==item.size||computed!==expected||(hashes.has(item.name)&&hashes.get(item.name)!==computed))throw Error('SHA-256 или размер не совпадает; файл не сохранён');
    hashes.set(item.name,computed);
    const objectUrl=URL.createObjectURL(new Blob(parts,{type:'application/octet-stream'}));
    const a=document.createElement('a');a.href=objectUrl;a.download=item.name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(objectUrl),30000);
    await refresh();setStatus('✓ SHA-256 совпадает. Сравните с хешем исходника на отправителе.');
  }catch(e){setStatus(e.message,true)}finally{busy=false;drop.disabled=false}
}
async function upload(items){
  if(busy)return;busy=true;drop.disabled=true;const errors=[];let ok=0;
  try{
    for(const file of items){
      if(file.size>52428800){errors.push(file.name+': больше 50 МиБ');continue}
      setStatus('SHA-256 и передача: '+file.name);
      try{
        const expected=await sha256File(file);
        const r=await fetch(base+'api/upload?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Content-SHA256':expected},body:file});
        const data=await r.json();if(!r.ok)throw Error(data.error||'Ошибка передачи');
        if(data.sha256!==expected||data.size!==file.size)throw Error('Сервер не подтвердил SHA-256');
        hashes.set(file.name,expected);ok++;
      }catch(e){errors.push(file.name+': '+e.message)}
    }
    await refresh();setStatus(errors.length?('Проверено: '+ok+'. '+errors.join('; ')):('✓ Файлов передано и проверено SHA-256: '+ok),!!errors.length);
  }finally{busy=false;drop.disabled=false;picker.value=''}
}
drop.onclick=()=>picker.click();picker.onchange=()=>upload([...picker.files]);drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');upload([...e.dataTransfer.files])};refresh();setInterval(()=>{if(!busy)refresh()},3500);
</script></body></html>"""

MAX_FILE = 50 * 1024 * 1024
MAX_TOTAL = 250 * 1024 * 1024
MAX_FILES = 500
MAX_ACTIVE_UPLOADS = 8
MAX_CONNECTIONS = 32
BODY_TIMEOUT = 120
DOWNLOAD_TIMEOUT = 120
IO_TIMEOUT = 30

def valid_name(value):
    return (value and value not in (".", "..") and not value.startswith(".") and
            len(value.encode("utf-8")) <= 200 and not any(c in value for c in "/\\\0") and
            not any(ord(c) < 32 or ord(c) == 127 for c in value))

def list_files(folder):
    result = []
    for p in sorted(folder.iterdir(), key=lambda p:p.name.casefold()):
        if valid_name(p.name) and not p.is_symlink() and p.is_file():
            result.append({"name": p.name, "size": p.stat().st_size})
    return result

def publish_upload(tmp, target):
    """Publish atomically without replacing an existing destination."""
    import ctypes
    link = getattr(os, "link", None)
    if link is not None:
        try:
            link(tmp, target)
            return
        except NotImplementedError:
            pass
        except OSError as exc:
            if exc.errno not in (errno.ENOSYS, errno.ENOTSUP, errno.EPERM, errno.EXDEV):
                raise
    fn = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if fn is None:
        raise OSError(errno.ENOTSUP, "Atomic no-overwrite publication unavailable")
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                   ctypes.c_char_p, ctypes.c_uint]
    fn.restype = ctypes.c_int
    if fn(-100, os.fsencode(tmp), -100, os.fsencode(target), 1) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(target))


HEADER_TIMEOUT = 10.0


def acquire_upload_storage(folder):
    """Lock a private staging directory before removing abandoned uploads."""
    import fcntl
    staging = folder / ".perekin-staging-v1"
    staging.mkdir(mode=0o700, exist_ok=True)
    if staging.is_symlink() or not staging.is_dir():
        raise OSError("Invalid staging directory")
    fd = os.open(staging / "lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for entry in staging.iterdir():
            if re.fullmatch(r"\.upload-[a-z0-9_]{8}", entry.name) and not entry.is_symlink() and entry.is_file():
                entry.unlink()
        return staging, fd
    except BaseException:
        os.close(fd)
        raise


def make_handler(folder, token, staging=None):
    if staging is None:
        staging = folder

    lock = threading.Lock()
    reserved = {}  # name -> declared size; accounts for unpublished uploads
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        def setup(self):
            super().setup()
            self.connection.settimeout(IO_TIMEOUT)
        def handle_one_request(self):
            # A socket idle timeout alone does not bound a trickling header.
            # Shut down the connection if the entire header phase exceeds its budget.
            done = threading.Event()
            def expire():
                if not done.is_set():
                    try: self.connection.shutdown(socket.SHUT_RDWR)
                    except OSError: pass
            timer = threading.Timer(HEADER_TIMEOUT, expire)
            timer.daemon = True
            self._header_done = done
            timer.start()
            try:
                super().handle_one_request()
            finally:
                done.set()
                timer.cancel()

        def parse_request(self):
            try:
                return super().parse_request()
            finally:
                self._header_done.set()

        def log_message(self, fmt, *args):
            pass  # Не выводить приватную ссылку в журнал.
        def send(self, code, payload, typ="application/json; charset=utf-8", extra=()):
            if isinstance(payload, (dict,list)):
                payload = json.dumps(payload, ensure_ascii=False).encode()
            elif isinstance(payload, str):
                payload = payload.encode()
            self.send_response(code)
            self.send_header("Content-Type", typ)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            for k,v in extra: self.send_header(k,v)
            try:
                self.end_headers()
                self.wfile.write(payload)
            except OSError:
                pass
        def route(self):
            u=urlsplit(self.path)
            parts=u.path.split("/",2)
            if len(parts)<2 or not hmac.compare_digest(parts[1].encode(),token.encode()):
                return None,u
            return parts[2] if len(parts)==3 else "",u
        def do_GET(self):
            route,u=self.route()
            if route is None: return self.send(404,{"error":"Ссылка недействительна"})
            if route=="": 
                if not u.path.endswith("/"):
                    return self.send(302,b"",extra=[("Location",u.path+"/")])
                return self.send(200,PAGE,"text/html; charset=utf-8")
            if route=="api/files":
                with lock: result=list_files(folder)
                return self.send(200,result)
            if route.startswith("download/"):
                name=unquote(route[len("download/"):])
                if not valid_name(name): return self.send(404,{"error":"Нет файла"})
                path=folder/name
                try:
                    # Only the open is synchronized; hash and network I/O are not.
                    with lock:
                        if path.is_symlink() or not path.is_file(): raise OSError()
                        stream=open(path,"rb")
                except OSError:
                    return self.send(404,{"error":"Нет файла"})
                with stream as f:
                    try:
                        size=os.fstat(f.fileno()).st_size
                        deadline=time.monotonic()+DOWNLOAD_TIMEOUT
                        digest=hashlib.sha256()
                        remaining=size
                        while remaining:
                            if time.monotonic()>=deadline:
                                return self.send(408,{"error":"Превышено время скачивания"})
                            chunk=f.read(min(64*1024,remaining))
                            if not chunk: raise OSError("File changed during hashing")
                            digest.update(chunk)
                            remaining-=len(chunk)
                        if time.monotonic()>=deadline:
                            return self.send(408,{"error":"Превышено время скачивания"})
                        f.seek(0)
                    except OSError:
                        return self.send(500,{"error":"Не удалось прочитать файл"})
                    # Once headers start, a failed transfer must not append a second response.
                    try:
                        self.send_response(200)
                        self.send_header("Content-Type","application/octet-stream")
                        self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(name,safe=""))
                        self.send_header("Content-Length",str(size))
                        self.send_header("X-Content-SHA256",digest.hexdigest())
                        self.send_header("Cache-Control","no-store")
                        self.send_header("X-Content-Type-Options","nosniff")
                        self.send_header("Referrer-Policy","no-referrer")
                        self.connection.settimeout(min(IO_TIMEOUT,max(0.001,deadline-time.monotonic())))
                        self.end_headers()
                        remaining=size
                        while remaining:
                            budget=deadline-time.monotonic()
                            if budget<=0: raise TimeoutError("Download deadline exceeded")
                            chunk=f.read(min(64*1024,remaining))
                            if not chunk: break
                            self.connection.settimeout(min(IO_TIMEOUT,budget))
                            self.wfile.write(chunk)
                            remaining-=len(chunk)
                    except OSError:
                        return
                return
            return self.send(404,{"error":"Нет такого адреса"})
        def do_POST(self):
            route,u=self.route()
            if route!="api/upload": return self.send(404,{"error":"Ссылка недействительна"})
            if self.headers.get("Content-Type")!="application/octet-stream" or self.headers.get("Transfer-Encoding"):
                return self.send(415,{"error":"Недопустимый формат"})
            from urllib.parse import parse_qs
            name=parse_qs(u.query).get("name",[""])[0]
            if not valid_name(name): return self.send(400,{"error":"Недопустимое имя файла"})
            lengths=self.headers.get_all("Content-Length",[])
            if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,10}",lengths[0]):
                return self.send(411,{"error":"Не указан корректный размер"})
            size=int(lengths[0])
            if size<0 or size>MAX_FILE: return self.send(413,{"error":"Максимум 50 МиБ"})
            expected=self.headers.get("X-Content-SHA256")
            if expected is None or not re.fullmatch(r"[a-fA-F0-9]{64}",expected):
                return self.send(400,{"error":"Некорректный SHA-256"})
            # Reserve name, file count and bytes atomically. Never read or write
            # to the network while holding this lock.
            failure=None
            with lock:
                existing=list_files(folder)
                if name in reserved or (folder/name).exists() or (folder/name).is_symlink():
                    failure=(409,{"error":"Файл с таким именем уже есть или загружается"})
                elif len(reserved)>=MAX_ACTIVE_UPLOADS:
                    failure=(503,{"error":"Слишком много одновременных загрузок"})
                elif (len(existing)+len(reserved)>=MAX_FILES or
                      sum(x["size"] for x in existing)+sum(reserved.values())+size>MAX_TOTAL):
                    failure=(507,{"error":"Лимит папки 250 МиБ или 500 файлов"})
                else:
                    reserved[name]=size
            if failure: return self.send(*failure)

            tmp=None
            published=False
            result=None
            try:
                digest=hashlib.sha256()
                deadline=time.monotonic()+BODY_TIMEOUT
                with tempfile.NamedTemporaryFile(dir=staging,prefix=".upload-",delete=False) as f:
                    tmp=Path(f.name);remaining=size
                    while remaining:
                        budget=deadline-time.monotonic()
                        if budget<=0: raise TimeoutError("Upload deadline exceeded")
                        self.connection.settimeout(min(IO_TIMEOUT,budget))
                        # read1 does not wait to fill the whole requested buffer.
                        chunk=self.rfile.read1(min(remaining,64*1024))
                        if not chunk: raise IOError("Неполная загрузка")
                        f.write(chunk);digest.update(chunk);remaining-=len(chunk)
                actual=digest.hexdigest()
                if not hmac.compare_digest(expected.lower(),actual):
                    result=(422,{"error":"SHA-256 не совпадает"})
                else:
                    with lock:
                        publish_upload(tmp,folder/name)
                        reserved.pop(name,None)
                        published=True
                    result=(201,{"name":name,"size":size,"sha256":actual})
            except FileExistsError: result=(409,{"error":"Файл уже существует"})
            except (TimeoutError,socket.timeout): result=(408,{"error":"Превышено время загрузки"})
            except OSError: result=(400,{"error":"Не удалось записать файл"})
            finally:
                try:
                    if tmp is not None: tmp.unlink(missing_ok=True)
                finally:
                    if not published:
                        with lock: reserved.pop(name,None)
                    self.connection.settimeout(IO_TIMEOUT)
            return self.send(*result)

    return Handler

class LimitedHTTPServer(ThreadingHTTPServer):
    """Bound handler threads; close excess connections without queueing work."""
    def __init__(self,*args,**kwargs):
        self.tls_context=kwargs.pop('tls_context',None)
        self.slots=threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(*args,**kwargs)

    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,address):
        try:
            if self.tls_context is not None:
                request.settimeout(HEADER_TIMEOUT)
                try:
                    request=self.tls_context.wrap_socket(request,server_side=True,do_handshake_on_connect=False)
                    request.do_handshake()
                except OSError:
                    self.shutdown_request(request)
                    return
            super().process_request_thread(request,address)
        finally:
            self.slots.release()


def lan_ipv4(value):
    """Validate a concrete IPv4 address, not a wildcard or loopback."""
    try:
        addr=ipaddress.IPv4Address(value)
        if addr.is_loopback or addr.is_unspecified or addr.is_multicast or addr.is_reserved:
            raise ValueError
        return str(addr)
    except ValueError:
        raise argparse.ArgumentTypeError("Укажите IPv4 из настроек Wi-Fi, например 192.168.1.23")


def interface_kind(name):
    # Only common physical Wi-Fi / Ethernet names; never guess from default route.
    if name.startswith(("wlan","wifi","wl","ap")): return "Wi-Fi"
    if name.startswith(("eth","en")): return "LAN"
    return None


def interface_names():
    try: return [name for _,name in socket.if_nameindex()]
    except (AttributeError,OSError): return []


def interface_ipv4(name):
    # Linux/Android fallback if the ip command or netlink is blocked.
    if not sys.platform.startswith(("linux","android")): return None
    try:
        import fcntl
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            request=struct.pack("256s",name.encode()[:15])
            flags=fcntl.ioctl(sock.fileno(),0x8913,request)  # SIOCGIFFLAGS
            if not struct.unpack_from("H",flags,16)[0]&1: return None  # IFF_UP
            result=fcntl.ioctl(sock.fileno(),0x8915,request)  # SIOCGIFADDR
            return socket.inet_ntoa(result[20:24])
    except (ImportError,OSError,ValueError): return None


def lan_addresses():
    """Find active Wi-Fi/Ethernet IPv4 addresses without consulting VPN routes."""
    found=[]
    def add(name,value):
        if not interface_kind(name): return
        try: value=lan_ipv4(value)
        except argparse.ArgumentTypeError: return
        if (name,value) not in found: found.append((name,value))
    try:
        result=subprocess.run(["ip","-o","-4","addr","show","up"],
                              capture_output=True,text=True,timeout=2,check=False)
        if result.returncode==0:
            for line in result.stdout.splitlines():
                match=re.match(r"^\d+:\s+(\S+)\s+inet\s+(\d+\.\d+\.\d+\.\d+)/",line)
                if match: add(match[1].split("@",1)[0],match[2])
    except (OSError,subprocess.SubprocessError): pass
    # Android may deny listing interfaces; probe common Wi-Fi names directly.
    names=dict.fromkeys(interface_names()+["wlan0","wlan1","ap0","eth0"])
    for name in names:
        if interface_kind(name) and not any(existing==name for existing,_ in found):
            value=interface_ipv4(name)
            if value: add(name,value)
    found.sort(key=lambda pair: interface_kind(pair[0])!="Wi-Fi")
    unique={}
    for name,value in found: unique.setdefault(value,name)
    return [(name,value) for value,name in unique.items()]


def main():
    parser=argparse.ArgumentParser(description="Перекинь: файлы в доверенной локальной сети")
    parser.add_argument("--lan",action="store_true",help="Разрешить доступ по локальной сети, HTTP без шифрования")
    parser.add_argument("--lan-ip",type=lan_ipv4,help="IPv4 телефона из настроек Wi-Fi (вместе с --lan)")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--folder",type=Path,default=Path(__file__).resolve().parent/"shared")
    parser.add_argument("--tls-cert",type=Path,help="PEM certificate chain for HTTPS")
    parser.add_argument("--tls-key",type=Path,help="PEM private key for HTTPS")
    args=parser.parse_args()
    if bool(args.tls_cert)!=bool(args.tls_key): parser.error("--tls-cert и --tls-key нужны вместе")
    tls=None
    if args.tls_cert:
        shared=args.folder.resolve()
        for credential in (args.tls_cert,args.tls_key):
            if shared in credential.resolve().parents or credential.resolve()==shared:
                parser.error("TLS certificate and key must be outside the shared folder")
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version=ssl.TLSVersion.TLSv1_2
        try: tls.load_cert_chain(str(args.tls_cert),str(args.tls_key))
        except (OSError,ValueError) as exc: parser.error(f"TLS: {exc}")
    scheme="https" if tls else "http"
    if args.lan_ip:
        if not args.lan: parser.error("--lan-ip требует --lan")
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as probe:
                probe.bind((args.lan_ip,0))
        except OSError:
            parser.error("--lan-ip не назначен этому устройству; проверьте IPv4 в настройках Wi-Fi")
    args.folder.mkdir(parents=True,exist_ok=True)
    token=secrets.token_urlsafe(24)
    addresses = [("вручную", args.lan_ip)] if args.lan_ip else (lan_addresses() if args.lan else [])
    if args.lan and not addresses:
        parser.error("Wi-Fi IPv4 не определён; укажите --lan-ip")
    host = addresses[0][1] if args.lan else "127.0.0.1"
    try: staging, storage_fd = acquire_upload_storage(args.folder.resolve())
    except (OSError, ImportError) as exc: parser.error(f"Хранилище загрузок: {exc}")
    try:
        server=LimitedHTTPServer((host,args.port),make_handler(args.folder.resolve(),token,staging),tls_context=tls)
        server.daemon_threads=False
    except BaseException:
        os.close(storage_fd)
        raise
    actual_port=server.server_address[1]
    print(f"Перекинь • Termux Lab\nПапка: {args.folder.resolve()}\nСсылка: {scheme}://{host}:{actual_port}/{token}/",flush=True)
    if args.lan:
        addresses=addresses[:1]
        for name,value in addresses:
            label=interface_kind(name) or "LAN"
            print(f"{label} ({name}): {scheme}://{value}:{actual_port}/{token}/",flush=True)
        if not addresses:
            print("Wi-Fi IPv4 не определён. Откройте настройки Wi-Fi на этом телефоне, найдите IPv4 и перезапустите:",flush=True)
            print(f"  python perekin.py --lan --lan-ip ВАШ_IP --port {actual_port}",flush=True)
            print(f"Или замените WIFI_IP в ссылке: {scheme}://WIFI_IP:{actual_port}/{token}/",flush=True)
        print("Другим устройствам нужна полная LAN/Wi-Fi ссылка. 127.0.0.1 работает только на этом телефоне.",flush=True)
        print("Если соединения нет: проверьте одну сеть Wi-Fi, VPN и изоляцию клиентов роутера.",flush=True)
        if not tls: print("Только доверенная сеть — HTTP без шифрования.",flush=True)
        else: print("HTTPS: клиент должен доверять сертификату и проверять имя/IP.",flush=True)
    print("Остановить: Ctrl+C. После нового запуска ссылка изменится.",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        try: server.server_close()
        finally: os.close(storage_fd)

if __name__=="__main__":
    main()

