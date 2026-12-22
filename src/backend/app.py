from reader import *
from project_paths import CODE, OBS, WEB, RESOURCES
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket,threading,webbrowser,subprocess
import updater
import migration
from situation import service as situation
from situation.brief import Controller as BriefController
monitor=None
briefing=None
hud=None
SITUATION_ASSETS={f'/situation/{name}':(name+'.html','text/html') for name in ('overlay','analysis','widget')}
SITUATION_ASSETS['/situation/preview']=SITUATION_ASSETS['/situation/overlay']
SITUATION_ASSETS.update({f'/situation/{name}.js':(name+'.js','text/javascript') for name in ('overlay','analysis','widget','poll','strip')})
import i18n
from i18n import heroes, maps
modes={50001:'快速比赛',50021:'人机合作',50031:'乱斗活动',50041:'试玩',50051:'非排名征召',50061:'英雄联赛',50071:'团队联赛',50091:'风暴联赛',50101:'乱斗 ARAM'}
modes[-1]='非匹配对局'
def library():
    games={};errors=[];total=0
    with closing(db()) as c:
        c.execute('BEGIN')
        revision=version(c)
        folder=str(replay_folder(c))
        ready=configured(c)
        tags=dict(c.execute('SELECT * FROM tags'))
        for path,owner,uid,payload,err in c.execute('SELECT path,owner,uid,payload,error FROM files ORDER BY path'):
            total+=1
            if err:
                errors.append([path,err])
                continue
            date,title,mode,players,build=json.loads(payload)
            for x in players:x[2]=heroes.get(x[2],x[2])
            valid=settled(players)
            g=dict(date=date,map=maps.get(title,title),mode=modes.get(mode,'其他 / 未识别'),players=players,valid=valid,build=build,id=uid)
            prev=games.get(uid)
            sources=prev['sources'] if prev else []
            sources.append([owner,path])
            g['sources']=sources
            if not prev or (valid,date)>(prev['valid'],prev['date']): games[uid]=g
    install,database=database_paths()
    return dict(games=sorted(games.values(),key=lambda x:x['date'],reverse=True),tags=tags,errors=errors,total=total,
                migration=dict(directory=str(install),atRoot=database.parent==install),
                root=folder,revision=revision,configured=ready,detected=not ready and Path(folder).is_dir())

host='127.0.0.1:18764'
url='http://'+host
lock=threading.Lock()
watcher=None
post=None
scan_thread=None
scan_again=False
ready_for_watch=threading.Event()
software=None

def run_scans():
    global scan_thread, scan_again
    while True:
        scan()
        with lock:
            if not scan_again:
                scan_thread=None
                ready_for_watch.set()
                return
            scan_again=False

def start_scan(wait=False,repeat=False):
    global scan_thread, scan_again
    with lock:
        if scan_thread is not None:
            scan_again |= repeat
            return
        status.update(busy=True,total=0,done=0)
        scan_thread=t=threading.Thread(target=run_scans,daemon=True)
        t.start()
    if wait:t.join(timeout=2)

def merge_library(folder, token):
    # Serialize the commit with scan startup. SQLite protects edits made by
    # the separate tag editor or the postgame watcher.
    with lock:
        if scan_thread is not None:
            raise ValueError('正在扫描录像，等扫描结束后再合并。')
        result=migration.merge(folder,token)
    if 'backup' in result:
        try:
            keys=result['settings']
            if watcher and 'live' in keys:
                from live import load_config
                watcher.config=load_config()
                watcher.commands.put('config')
            if monitor and any(k in keys for k in ('situation_live','situation_recap','situation_style')):
                monitor.reload_preferences()
            if briefing and 'brief' in keys:
                briefing.reload()
            if hud and 'score_hud' in keys:
                hud.reload()
            with closing(db()) as c:
                if post and 'post_popup' in keys:
                    post.enabled=c.execute("SELECT value FROM settings WHERE id='post_popup'").fetchone()==('1',)
                if configured(c):ready_for_watch.set()
        except (sqlite3.Error,ValueError,OSError):
            result['restart']=True
    return result

class LocalServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets two listeners share the same address.
    allow_reuse_address = os.name != 'nt'
    allow_reuse_port = False

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def existing_instance():
    """Only reuse a local notebook that supports the current settings page."""
    try:
        with closing(HTTPConnection(host, timeout=3)) as client:
            client.request('GET', '/health')
            health = client.getresponse()
            if health.status != 200 or health.read(64) != b'"storm-notebook"':
                return None
            client.request('GET', '/language')
            language = client.getresponse()
            if language.status != 200 or language.read(32) not in (b'"en"', b'"zh-CN"'):
                return 'outdated'
            client.request('GET', '/brief')
            return 'ready' if client.getresponse().status == 200 else 'outdated'
    except (OSError, HTTPException):
        return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,x,kind='application/json'):
        data=x if isinstance(x,bytes) else dump(x).encode()
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        ancestors="'self'" if self.path in ('/situation/widget','/situation/preview','/situation/overlay?game') else "'none'"
        images="img-src 'self' blob:; " if self.path=='/situation/overlay?game' else ''
        self.send_header('Content-Security-Policy',f"default-src 'self'; {images} style-src 'self' 'unsafe-inline'; frame-ancestors {ancestors}; base-uri 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=host:return self.send_error(403)
        path=self.path.partition('?')[0]
        if path=='/i18n.js':return self.send(i18n.script(),'text/javascript')
        if path=='/language':return self.send(i18n.language())
        if path=='/release-notes':
            try:
                notes=(RESOURCES/'releases.json').read_bytes()
            except OSError:
                return self.send_error(404)
            return self.send(notes)
        if path in SITUATION_ASSETS:
            name,kind=SITUATION_ASSETS[path]
            return self.send((WEB/'situation'/name).read_bytes(),kind)
        if monitor and path=='/situation/recap':return self.send(monitor.recap_settings())
        if monitor and path=='/situation/state':return self.send(monitor.state())
        if monitor and path=='/situation/data':return self.send(monitor.snapshot[1])
        review=re.fullmatch(r'/game/([0-9a-f]{24})/(analysis|scores)',path)
        if review:
            if review[2]=='analysis':return self.send((WEB/'situation/analysis.html').read_bytes(),'text/html')
            return self.send(situation.review(review[1]))
        if self.path=='/hud':return self.send(hud.command())
        if self.path=='/brief' and briefing:return self.send(briefing.status())
        if self.path=='/library':return self.send(library())
        chat_request=re.fullmatch(r'/game/([0-9a-f]{24})/chat',self.path)
        if chat_request:
            from chat import game_chat
            return self.send(game_chat(chat_request[1]))
        if self.path=='/status':return self.send(status.copy())
        if self.path=='/software' and software:return self.send(software.status())
        if self.path=='/live' and watcher:return self.send(watcher.state())
        if self.path=='/obs/state':
            from live import obs_state,display_panel
            return self.send(obs_state(display_panel(watcher.panel) if watcher and watcher.panel else None))
        if self.path=='/updates' and post:
            with closing(db()) as c:rev=version(c)
            return self.send(dict(revision=rev,enabled=post.enabled,message=post.message,busy=status.get('busy',False)))
        if self.path=='/health':return self.send('storm-notebook')
        static={'/':(WEB/'index.html','text/html'),'/app.js':(WEB/'app.js','text/javascript'),'/style.css':(WEB/'style.css','text/css')}
        static.update({'/obs':(OBS/'obs.html','text/html'),'/obs/':(OBS/'obs.html','text/html'),
                       '/obs/tracks.js':(OBS/'obs-tracks.js','text/javascript'),
                       '/obs/scenes.js':(OBS/'obs-scenes.js','text/javascript'),
                       '/obs/overlay.css':(OBS/'obs.css','text/css'),'/obs/overlay.js':(OBS/'obs.js','text/javascript')})
        if self.path not in static:return self.send_error(404)
        name,mime=static[self.path]
        self.send(name.read_bytes(),mime)
    def do_POST(self):
        if self.headers.get('Host')!=host or self.headers.get('Origin')!=url:return self.send_error(403)
        if self.path=='/language':
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=32:raise ValueError()
                value=i18n.save(json.loads(self.rfile.read(size)))
            except (ValueError,TypeError):return self.send_error(400)
            except OSError:return self.send_error(500)
            return self.send(value)
        if self.path=='/hud/render' and hud:
            if self.headers.get('Content-Length')!='2' or self.rfile.read(2)!=b'{}':return self.send_error(400)
            try:
                return self.send(hud.renderer.next_frame())
            except ConnectionError:
                return
        if self.path.startswith('/hud/frame/') and hud:
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=704*480*3:raise ValueError()
                return self.send(hud.renderer.accept(self.path[11:], self.rfile.read(size)))
            except ValueError:return self.send_error(400)
        if self.path=='/hud':
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=256:raise ValueError()
                return self.send(hud.command(json.loads(self.rfile.read(size))))
            except (TypeError,ValueError):return self.send_error(400)
            except sqlite3.Error:return self.send_error(500)
        if self.path=='/brief' and briefing:
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=256:raise ValueError()
                return self.send(briefing.command(json.loads(self.rfile.read(size))))
            except (ValueError,TypeError):return self.send_error(400)
            except sqlite3.Error:return self.send({'error':'简报设置保存失败，请重试'})
        if monitor and self.path in ('/situation','/situation/recap','/situation/preview','/situation/style'):
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=(16 if self.path=='/situation' else 512):raise ValueError()
                configure={'/situation':monitor.configure, '/situation/recap':monitor.configure_recap,
                           '/situation/style':monitor.configure_style,
                           '/situation/preview':monitor.preview_command}[self.path]
                return self.send(configure(json.loads(self.rfile.read(size))))
            except (ValueError,TypeError):return self.send_error(400)
            except sqlite3.Error:return self.send_error(500)
        if self.path=='/software' and software:
            try:
                size=int(self.headers['Content-Length'])
                if not 0<size<=64:raise ValueError()
                return self.send(software.command(json.loads(self.rfile.read(size))))
            except (ValueError,TypeError):return self.send_error(400)
        if self.path=='/scan':
            with closing(db()) as c:
                if not configured(c):return self.send_error(409)
            start_scan()
            return self.send(True)
        if self.path in ('/migration/preview','/migration/merge'):
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=32768:raise ValueError('路径长度无效。')
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict):raise ValueError('请选择旧版本文件夹。')
                token=None
                if self.path=='/migration/merge':
                    token=data.get('token')
                    if not isinstance(token,str) or not re.fullmatch('[a-f0-9]{64}',token):
                        raise ValueError('请先预览旧版数据。')
                result=merge_library(data.get('folder'),token)
            except (TypeError,ValueError) as e:
                result={'error':str(e)}
            except sqlite3.Error:
                result={'error':'无法读取或写入数据库。请关闭旧版和标签编辑器，确认数据库完整、磁盘空间充足。'}
            except OSError:
                result={'error':'读写失败，请检查目录权限、可用空间和旧版文件是否完整。'}
            return self.send(result)
        if self.path in ('/folder/pick','/migration/pick'):
            try:
                args=([str(database_paths()[0].parent),'--migration'] if self.path=='/migration/pick'
                      else [str(replay_folder())])
                result=subprocess.run([sys.executable,'-E',str(CODE/'choose_folder.py'),*args],
                                      capture_output=True,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
                return self.send(result.stdout.decode('utf-8'))
            except (OSError,subprocess.SubprocessError):
                return self.send({'error':'无法打开选择窗口，可直接输入路径'})
        if self.path=='/folder':
            try:
                size=int(self.headers['Content-Length'])
                if not 0<size<=32768:raise ValueError('路径长度无效')
                folder=set_replay_folder(json.loads(self.rfile.read(size)))
                start_scan(repeat=True)
                return self.send({'folder':str(folder)})
            except (OSError,TypeError,ValueError) as e:
                return self.send({'error':str(e)})
        if self.path=='/postgame' and post:
            try:
                size=int(self.headers['Content-Length'])
                if not 0<size<=128:raise ValueError()
                cmd=json.loads(self.rfile.read(size))
                if isinstance(cmd,bool):post.configure(cmd)
                elif cmd=='recent' or re.fullmatch('[0-9a-f]{24}',cmd):post.commands.put(cmd)
                else:raise ValueError()
                return self.send(True)
            except (ValueError,TypeError):return self.send_error(400)
        if self.path=='/live' and watcher:
            try:
                size=int(self.headers['Content-Length'])
                if not 0<size<=1024:raise ValueError()
                command=json.loads(self.rfile.read(size))
                if isinstance(command,dict):watcher.configure(command)
                elif command in ('demo','show','end'):watcher.commands.put(command)
                elif isinstance(command,str) and command.startswith('demo:') and 5<len(command)<=100:
                    watcher.commands.put(command)
                else:raise ValueError()
                return self.send(True)
            except (ValueError,TypeError):return self.send_error(400)
        if self.path=='/tag':
            try:
                size=int(self.headers['Content-Length'])
                if not 0<size<=16384:raise ValueError()
                uid,value,before=json.loads(self.rfile.read(size))
                with closing(db()) as c:
                    conflicts=save_tags(c,[(uid,before,value)])
                return self.send(conflicts)
            except (ValueError,TypeError):return self.send_error(400)
        return self.send_error(404)
class LegacySource(BaseHTTPRequestHandler):
    """Keep existing OBS URLs working without a second launcher or model."""
    def log_message(self,*args):pass
    def do_GET(self):
        if self.headers.get('Host') not in ('127.0.0.1:18647','localhost:18647'):
            return self.send_error(403)
        path=self.path.partition('?')[0]
        if path=='/':path='/analysis'
        if path not in ('/overlay','/analysis'):return self.send_error(404)
        self.send_response(302)
        self.send_header('Location',url+'/situation'+path)
        self.send_header('Cache-Control','no-store')
        self.end_headers()

if __name__=='__main__':
    lang=i18n.language()
    def tr(key):return i18n.translate(key,lang)
    try:
        server=LocalServer(('127.0.0.1',18764),Handler)
    except OSError:
        running=existing_instance()
        if running=='ready':
            if '--test' not in sys.argv:webbrowser.open(url)
            sys.exit()
        if running=='outdated':
            print(tr('旧版小本本仍在运行。请关闭所有小本本运行窗口，再双击新版的「启动风暴小本本.cmd」。'),flush=True)
            sys.exit(1)
        raise
    from live import Watcher
    from postgame import Postgame
    monitor=situation.Monitor()
    briefing=BriefController(monitor)
    from situation.hud import Hud
    hud=Hud(monitor)
    threading.Thread(target=monitor.run,daemon=True,name='situation-monitor').start()
    try:
        compat=LocalServer(('127.0.0.1',18647),LegacySource)
    except OSError:
        print(tr('旧直播地址被占用，请使用「局势直播」中的新地址。'),flush=True)
    else:
        threading.Thread(target=compat.serve_forever,daemon=True,name='legacy-source').start()
    watcher=Watcher(library,maps,lambda:start_scan(True))
    post=Postgame(library,lambda uid:watcher.commands.put(('finished',uid)))
    with closing(db()) as c:
        if configured(c):ready_for_watch.set()
    def start_services():
        ready_for_watch.wait()
        threading.Thread(target=post.run,daemon=True).start()
        watcher.run()
    if '--boot' in sys.argv:
        token=sys.argv[sys.argv.index('--boot')+1]
        if not re.fullmatch('[0-9a-f]{24}',token):raise ValueError('无效的启动标识')
        root=updater.home(BASE)
        updater.confirm_start(root,BASE.parent.name)
        (updater.storage(root)/('ready-'+token)).touch(exist_ok=False)
    software=updater.Updater()
    if '--test' not in sys.argv:
        software.start()
        briefing.start()
        threading.Thread(target=hud.run, daemon=True, name="score-hud").start()
    threading.Thread(target=start_services,daemon=True).start()
    print(tr('风暴小本本')+'  '+url+'\n'+tr('保持此窗口运行即可自动识别加载阵容并导入赛后录像。'),flush=True)
    if '--test' not in sys.argv:webbrowser.open(url)
    try:server.serve_forever()
    finally:
        hud.close()
        briefing.close()
