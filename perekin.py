#!/usr/bin/env python3
"""Перекинь — локальный обмен файлами. Python 3.9+, стандартная библиотека."""
import argparse
import errno
import hmac
import json
import os
import secrets
import shutil
import socket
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
.status{min-height:26px;margin:12px 0 19px;font-size:14px;color:#b4fa7e}.status.bad{color:#ffb5a9}.section{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}.count{font-size:13px;color:#a8bcb2}.files{display:grid;gap:8px}.file{border:1px solid #334744;background:#192321;padding:13px 15px;min-height:65px;border-radius:13px;display:flex;align-items:center;gap:13px}.file .icon{width:36px;height:36px;border-radius:9px;background:#2c4035;display:grid;place-items:center;color:#b4fa7e;font-weight:bold}.name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:650;font-size:14px}.meta{color:#a8bcb2;font-size:12px;margin-top:3px}.details{flex:1;min-width:0}a.download{background:#b4fa7e;border-radius:10px;color:#152019;text-decoration:none;font-size:13px;font-weight:800;padding:11px 15px}a.download:hover{background:#d6ffb5}.empty{padding:18px;color:#a8bcb2;text-align:center;border:1px solid #334744;border-radius:13px}
footer{font-size:12px;color:#a8bcb2;margin-top:25px;line-height:1.6}button{font:inherit;color:inherit;background:transparent;border:0;padding:0}
</style></head>
<body><main><header><div class="brand"><span class="logo">↔</span> TERMUX LAB</div><div class="pill"><span class="dot"></span> Локальная сессия</div></header>
<h1>Пере<em>кинь.</em></h1><p>Обменивайтесь файлами в одной сети Wi-Fi. Без облака и аккаунтов.</p>
<button type="button" class="drop" id="drop"><span><span class="upload-icon">↑</span><strong>Выберите или перетащите файл</strong><small>До 50 МиБ на файл • хранится на устройстве-сервере</small></span></button>
<input type="file" id="picker" hidden multiple><div class="status" id="status" role="status" aria-live="polite"></div>
<div class="section"><h2>Файлы для обмена</h2><span class="count" id="count"></span></div><div class="files" id="files"></div>
<footer>Ссылка действует, пока работает сервер. Используйте только свою доверенную локальную сеть: соединение HTTP не шифруется.</footer></main>
<script>
const status=document.querySelector('#status'), picker=document.querySelector('#picker'),drop=document.querySelector('#drop'),files=document.querySelector('#files');
const base=location.pathname.endsWith('/')?location.pathname:location.pathname+'/';
let busy=false;
function setStatus(s,bad=false){status.textContent=s;status.classList.toggle('bad',bad)}
function format(n){return n<1024?n+' Б':n<1048576?(n/1024).toFixed(1)+' КиБ':(n/1048576).toFixed(1)+' МиБ'}
async function refresh(){try{const r=await fetch(base+'api/files',{cache:'no-store'});if(!r.ok)throw Error('Сервер недоступен');const list=await r.json();files.replaceChildren();document.querySelector('#count').textContent=list.length+' шт.';if(!list.length){const e=document.createElement('div');e.className='empty';e.textContent='Пока пусто. Добавьте первый файл.';files.append(e)}for(const item of list){const row=document.createElement('div');row.className='file'; const ic=document.createElement('div');ic.className='icon';ic.textContent='↓';const details=document.createElement('div');details.className='details';const name=document.createElement('div');name.className='name';name.textContent=item.name;const meta=document.createElement('div');meta.className='meta';meta.textContent=format(item.size);details.append(name,meta);const a=document.createElement('a');a.className='download';a.textContent='Скачать';a.href=base+'download/'+encodeURIComponent(item.name);row.append(ic,details,a);files.append(row)}}catch(e){setStatus(e.message,true)}}
async function upload(items){if(busy)return;busy=true;drop.disabled=true;const errors=[];let ok=0;try{for(const file of items){if(file.size>52428800){errors.push(file.name+': больше 50 МиБ');continue}setStatus('Передача: '+file.name);try{const r=await fetch(base+'api/upload?name='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});const data=await r.json();if(!r.ok)throw Error(data.error||'Ошибка передачи');ok++}catch(e){errors.push(file.name+': '+e.message)}}await refresh();setStatus(errors.length?('Загружено: '+ok+'. '+errors.join('; ')):('✓ Файлов передано: '+ok),!!errors.length)}finally{busy=false;drop.disabled=false;picker.value=''}}
drop.onclick=()=>picker.click();picker.onchange=()=>upload([...picker.files]);drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');upload([...e.dataTransfer.files])};refresh();setInterval(()=>{if(!busy)refresh()},3500);
</script></body></html>"""

MAX_FILE = 50 * 1024 * 1024
MAX_TOTAL = 250 * 1024 * 1024
MAX_FILES = 500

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
    """Publish a complete file without replacing an existing name.

    Caller holds the session lock. The private directory must not be changed
    by other processes during publication.
    """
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
    # Android Python can omit os.link. Reserve the destination exclusively,
    # then atomically replace our own reservation with the completed upload.
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.close(fd)
        os.replace(tmp, target)
    except BaseException:
        target.unlink(missing_ok=True)
        raise


def make_handler(folder, token):
    lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"
        def setup(self):
            super().setup()
            self.connection.settimeout(30)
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
            self.end_headers()
            self.wfile.write(payload)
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
                    # Do not open a temporary reservation during publication.
                    with lock:
                        if path.is_symlink() or not path.is_file(): raise OSError()
                        stream=open(path,"rb")
                    with stream as f:
                        self.send_response(200)
                        self.send_header("Content-Type","application/octet-stream")
                        self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(name,safe=""))
                        self.send_header("Content-Length",str(os.fstat(f.fileno()).st_size))
                        self.send_header("Cache-Control","no-store")
                        self.send_header("X-Content-Type-Options","nosniff")
                        self.send_header("Referrer-Policy","no-referrer")
                        self.end_headers()
                        shutil.copyfileobj(f,self.wfile,64*1024)
                except (BrokenPipeError, ConnectionResetError): return
                except OSError:
                    self.send(404,{"error":"Нет файла"})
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
            try: size=int(self.headers.get("Content-Length",""))
            except ValueError: return self.send(411,{"error":"Не указан размер"})
            if size<0 or size>MAX_FILE: return self.send(413,{"error":"Максимум 50 МиБ"})
            with lock:
                existing=list_files(folder)
                if len(existing)>=MAX_FILES or sum(x["size"] for x in existing)+size>MAX_TOTAL:
                    return self.send(507,{"error":"Лимит папки 250 МиБ или 500 файлов"})
                if (folder/name).exists() or (folder/name).is_symlink():
                    return self.send(409,{"error":"Файл с таким именем уже есть"})
                tmp=None
                try:
                    with tempfile.NamedTemporaryFile(dir=folder,prefix=".upload-",delete=False) as f:
                        tmp=Path(f.name);remaining=size
                        while remaining:
                            chunk=self.rfile.read(min(remaining,64*1024))
                            if not chunk: raise IOError("Неполная загрузка")
                            f.write(chunk);remaining-=len(chunk)
                    publish_upload(tmp,folder/name)
                except FileExistsError: return self.send(409,{"error":"Файл уже существует"})
                except (OSError,TimeoutError): return self.send(400,{"error":"Не удалось записать файл"})
                finally:
                    if tmp is not None: tmp.unlink(missing_ok=True)
            return self.send(201,{"name":name,"size":size})
    return Handler

def lan_ip():
    try:
        # UDP connect chooses a local interface, sends no application data.
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1",9))
            return s.getsockname()[0]
    except OSError:
        return "<IP смартфона в Wi-Fi>"

def main():
    parser=argparse.ArgumentParser(description="Перекинь: файлы в доверенной локальной сети")
    parser.add_argument("--lan",action="store_true",help="Разрешить доступ по локальной сети, HTTP без шифрования")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--folder",type=Path,default=Path(__file__).resolve().parent/"shared")
    args=parser.parse_args()
    args.folder.mkdir(parents=True,exist_ok=True)
    token=secrets.token_urlsafe(24)
    host="0.0.0.0" if args.lan else "127.0.0.1"
    server=ThreadingHTTPServer((host,args.port),make_handler(args.folder.resolve(),token))
    actual_port=server.server_address[1]
    print(f"Перекинь • Termux Lab\nПапка: {args.folder.resolve()}\nЛокально: http://127.0.0.1:{actual_port}/{token}/",flush=True)
    if args.lan:
        print(f"Wi-Fi: http://{lan_ip()}:{actual_port}/{token}/\nТолько доверенная сеть — HTTP без шифрования.",flush=True)
    print("Остановить: Ctrl+C. После нового запуска ссылка изменится.",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__":
    main()
