import os, subprocess, queue, time, json, hashlib, re, threading
from collections import Counter
from pathlib import Path
from contextlib import closing
import i18n
from project_paths import OVERLAY, RESOURCES
from reader import BASE, DOTNET, db, dump, mpyq

DLL=BASE/'vendor/HeroesDecode/tools/net10.0/any/Lobby.dll'
TEMP=Path(os.environ.get('TEMP',''))/'Heroes of the Storm'
DEFAULT=dict(enabled=True,seconds=30,scope='all',me='')
TOON=re.compile(r'[1-9]\d*-Hero-\d+-[1-9]\d*')
# 加载大厅里的英雄属性 ID → TargetPortrait 图片 slug，用于浮窗的“当前英雄”列。
hero_attrs=json.loads((RESOURCES/'hero-attributes.json').read_text(encoding='utf8'))

def decode(raw):
    if not 100<len(raw)<8000000:raise ValueError('大厅文件大小异常')
    proc=subprocess.run([DOTNET,str(DLL)],input=raw,capture_output=True,timeout=10,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:raise ValueError('大厅暂时无法解析 · '+proc.stderr.decode('utf8','replace')[:120])
    lobby=json.loads(proc.stdout)
    for p in lobby['players']:
        if not p['id']:p['kind']='Unknown'
    return lobby

def parties(raw,players):
    """组队返回组号；只有大厅明确标记单排才返回 0；无法判断保留未知。"""
    found,ids={},{}
    for p in players:
        uid=p['id'];party=p.get('party')
        if not uid or not party:continue
        key=(p['team'],party)
        if key not in ids:ids[key]=len(ids)+1
        found[uid]=ids[key]
    if raw is None:return found
    # 单排仍需大厅里的明确标记；昵称匹配不唯一或字段缺失时保持未知。
    for p in players:
        uid=p['id']
        if not uid or uid in found or 'party' not in p or p.get('party'):continue
        name=p['name'].encode()
        hits=[m.start() for m in re.finditer(re.escape(name),raw) if m.start()>=15 and raw[m.start()-1]==len(name)]
        if len(hits)==1:
            j=hits[0]
            if raw[j-2]&48==32 and raw[j-7:j-5]==b'\x40\x00':
                found[uid]=0
    return found

def match_id(lobby):
    ids=sorted(p['id'] for p in lobby['players'] if p['kind']=='Human')
    return hashlib.sha256(dump([lobby['build'],lobby['seed'],ids]).encode()).hexdigest()[:24]

def summary(lobby,lib,config,title,preview=None,groups=None):
    roster=lobby['players']
    people=[p for p in roster if p['kind']=='Human']
    ids=[p['id'] for p in people]
    if (not 2<=len(roster)<=10 or {p['team'] for p in roster}!={0,1} or
        not people or len(set(ids))!=len(ids) or any(not TOON.fullmatch(uid) for uid in ids)):
        raise ValueError('阵容或玩家 ID 不完整，未显示标签')
    games=lib['games']
    owners={s[0] for g in games for s in g['sources'] if s[0]}
    mine=[p for p in people if p['owner']]
    if config['me'] and not preview:
        mine=[p for p in people if p['id']==config['me']]
    elif not mine:
        mine=[p for p in people if p['id'] in owners]
    if len(mine)!=1:raise ValueError('无法唯一确定本人，请在加载浮窗中指定本局账号')
    me=mine[0]
    gameid=match_id(lobby)
    record=next((g for g in games if g['id']==gameid),None)
    cutoff=preview or record
    current=config['scope']=='current'
    my_heroes=Counter()
    my_record=[0,0,0]
    my_map=[0,0,0]
    people=[p for p in people if p is not me]
    history={p['id']:{'hero':Counter(),'ally':[0,0,0],'enemy':[0,0,0]} for p in people}
    for g in games:
        if cutoff and g['date']>=cutoff['date']:continue
        src={me['id']} if current else {s[0] for s in g['sources']}
        own=[p for p in g['players'] if p[0] and p[0] in src]
        if current and len(own)!=1:continue
        if len(own)==1:
            hero=own[0][2]
            if hero:my_heroes[hero]+=1
            if g['valid']:
                outcome=own[0][4]
                my_record[0]+=1
                my_record[outcome]+=1
                if g['map']==title:
                    my_map[0]+=1
                    my_map[outcome]+=1
        for p in g['players']:
            if p[0] not in history:continue
            h=history[p[0]]
            if p[2]:h['hero'][p[2]]+=1
            if len(own)!=1 or p==own[0]:continue
            s=h['ally' if p[3]==own[0][3] else 'enemy']
            s[0]+=1
            if g['valid']:s[own[0][4]]+=1
    def result(s):
        n,w,l=s
        if not n:return '0 局 · —'
        return str(n)+' 局'+('*' if w+l<n else '')+' · '+(f'{100*w/(w+l):.1f}%' if w+l else '—')
    def rate(s):
        n,w,l=s
        return f'{100*w/(w+l):.1f}%' if w+l else '—'
    def favorites(heroes):
        top=heroes.most_common(2)
        text='\n'.join(f'{name} × {count}' for name,count in top) or '暂无历史'
        items=[dict(name=name,slug=portraits.get(name,''),count=count) for name,count in top]
        return text,items

    portraits=lib.get('heroPortraits') or {}
    groups=groups or {}
    rows=[]
    for p in sorted(roster,key=lambda p:p['team']!=me['team']):
        if p is me:continue
        uid=p['id'];human=p['kind']=='Human'
        h=history.get(uid) if human else None
        fav,favs=favorites(h['hero']) if h else ('—',[])
        rows.append(dict(side='队友' if p['team']==me['team'] else '对手',
            name=(p['name'] or uid) if human else '电脑 / 无账号',id=uid if human else '',
            hasTag=uid in lib['tags'],tag=lib['tags'].get(uid,'无标签') if human else '—',
            fav=fav,favs=favs,hero=hero_attrs.get(p.get('hero') or '','') if human else '',
            ally=result(h['ally']) if h else '—',enemy=result(h['enemy']) if h else '—',
            party=groups.get(uid) if human else None,
            counts=[h['ally'],h['enemy']] if h else []))
    my_fav,my_favs=favorites(my_heroes)
    # 本人单独一行，不进入 rows，避免影响直播源的 5v5 渲染。
    me_row=dict(side='我',name=me['name'] or me['id'],id=me['id'],
        hasTag=me['id'] in lib['tags'],tag=lib['tags'].get(me['id'],'无标签'),fav=my_fav,favs=my_favs,
        hero=hero_attrs.get(me.get('hero') or '',''),
        ally='本图 · '+rate(my_map),enemy='总计 · '+rate(my_record),counts=[my_map,my_record],
        party=groups.get(me['id']))
    return dict(title=('历史预览' if preview else '本局阵容')+'   ·   '+title+'   ·   '+me['name'],
                subtitle=('仅当前账号' if current else '合并目录账号')+'   /   全部模式   /   '+me['id']+
                ('   /   '+preview['date'][:16]+' 之前' if preview else ''),
                account=me['id'],before=preview['date'][:16] if preview else '',
                map=title,player=me['name'],preview=preview is not None,scope=config['scope'],
                personal=dict(fav=my_fav,favs=my_favs,mapRecord=result(my_map),overall=result(my_record)),
                me=me_row,rows=rows,seconds=config['seconds'])

def display_panel(panel):
    # Keep raw team/map keys for filtering and animation selection. Never
    # translate a player name or a user-entered tag, even if it matches a key.
    if not panel or i18n.language()!='en':
        return panel
    def record(value):
        return value.replace(' 局',' game' if value.startswith('1 局') else ' games')
    def favorites(value):
        return '\n'.join(i18n.EN.get(hero,hero)+sep+n for line in value.split('\n')
                         for hero,sep,n in [line.partition(' × ')])
    def fav_items(items):
        return [dict(item,name=i18n.EN.get(item['name'],item['name'])) for item in items]
    rows=[]
    for r in panel['rows']:
        rows.append(dict(r,name=r['name'] if r['id'] else 'AI / No account',
                         tag=r['tag'] if r.get('hasTag') or not r['id'] else 'No tags',
                         fav=favorites(r['fav']),favs=fav_items(r.get('favs') or []),
                         ally=record(r['ally']),enemy=record(r['enemy'])))
    p=panel['personal']
    personal=dict(fav=favorites(p['fav']),favs=fav_items(p.get('favs') or []),
                  mapRecord=record(p['mapRecord']),overall=record(p['overall']))
    me=None
    if panel.get('me'):
        r=panel['me']
        me=dict(r,fav=favorites(r['fav']),favs=fav_items(r.get('favs') or []),
                tag=r['tag'] if r.get('hasTag') else 'No tags',
                ally=r['ally'].replace('本图',i18n.EN.get('本图','Map')),
                enemy=r['enemy'].replace('总计',i18n.EN.get('总计','Overall')))
    title='Preview' if panel['preview'] else 'Lineup'
    scope='Current account' if panel['scope']=='current' else 'All local accounts'
    suffix='   /   Before '+panel['before'] if panel['before'] else ''
    return dict(panel,english=True,rows=rows,personal=personal,me=me,
                title='   ·   '.join((title,i18n.EN.get(panel['map'],panel['map']),panel['player'])),
                subtitle=scope+'   /   All modes   /   '+panel['account']+suffix)


def obs_state(panel):
    """Construct the broadcast response from an explicit list of display fields."""
    if panel is None:
        return {'overlay':None}
    remaining=None
    if panel['seconds']:
        remaining=int((panel['shown_at']+panel['seconds']-time.monotonic())*1000)
        if remaining<=0:
            return {'overlay':None}
    rows=[{field:row[field] for field in ('side','name','fav','favs','ally','enemy')}
          for row in panel['rows']]
    personal=panel.get('personal',{})
    own={key:personal.get(key,'—') for key in ('fav','favs','mapRecord','overall')}
    return {'opening':panel.get('opening'), 'overlay':{'map':panel['map'],'player':panel['player'],'preview':panel['preview'],
                       'scope':panel['scope'],'personal':own,'rows':rows},'remainingMs':remaining}

def validate_config(c):
    if (not isinstance(c,dict) or set(c)!=set(DEFAULT) or type(c['enabled'])!=bool
        or type(c['seconds']) is not int or c['seconds'] not in (0,20,30,45,90)
        or c['scope'] not in ('all','current') or not isinstance(c['me'],str)
        or (c['me'] and not TOON.fullmatch(c['me']))):
        raise ValueError('浮窗设置无效')
    return c

def load_config():
    # Migrate the old default once. A later explicit selection of 45 seconds
    # must survive restarts, including starts from the automatic updater.
    with closing(db()) as c, c:
        c.execute('BEGIN IMMEDIATE')
        saved=c.execute("SELECT value FROM settings WHERE id='live'").fetchone()
        config=json.loads(saved[0]) if saved else DEFAULT.copy()
        migrated=c.execute("SELECT 1 FROM settings WHERE id='live_hide_30_migrated'").fetchone()
        if not migrated:
            if saved and config.get('seconds')==45:
                config['seconds']=30
                c.execute("UPDATE settings SET value=? WHERE id='live'",(dump(config),))
            c.execute("INSERT INTO settings VALUES ('live_hide_30_migrated','1')")
        return config

class Watcher:
    def __init__(self,library,maps,scan_new):
        self.library=library
        self.maps=maps
        self.scan_new=scan_new
        self.commands=queue.Queue()
        self.config=load_config()
        self.proc=None
        self.last=None
        self.panel=None
        self.opening=None
        self.message='等待加载界面'
        self.seen={}
        self.directory=TEMP

    def configure(self,c):
        validate_config(c)
        with closing(db()) as con:
            con.execute("INSERT OR REPLACE INTO settings VALUES ('live',?)",(dump(c),))
            con.commit()
        self.config=c
        self.commands.put('config')

    def state(self):
        return dict(config=self.config,message=self.message,panel=display_panel(self.panel),directory=str(self.directory))

    def close(self):
        if self.proc:
            try:self.proc.stdin.close()
            except OSError:pass
            try:self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:self.proc.kill()
            self.proc=None

    def show(self,lobby,preview=None,raw=None,lib=None,replay_intro=False):
        if replay_intro or not self.last or self.last[0]!=lobby or bool(self.last[1])!=bool(preview):
            self.opening=str(time.monotonic_ns())
        self.close()
        self.panel=None
        self.last=(lobby,preview,raw)
        lib=lib or self.library()
        title=self.maps.get(lobby['map'],lobby['map']) or '未知地图'
        panel=summary(lobby,lib,self.config,title,preview,parties(raw,lobby['players']))
        panel['shown_at']=time.monotonic()
        panel['opening']=self.opening
        self.panel=panel
        self.proc=subprocess.Popen([str(OVERLAY)],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        self.proc.stdin.write((dump(display_panel(panel))+'\n').encode())
        self.proc.stdin.flush()
        self.message='正在展示历史预览' if preview else '已识别本局 · '+time.strftime('%H:%M:%S')

    def demo(self,title=None):
        lib=self.library()
        for g in lib['games']:
            if title and g['map']!=title:continue
            if not g['valid'] or not all(p[0] for p in g['players']):continue
            if title and (len(g['players'])!=10 or sum(p[3]==0 for p in g['players'])!=5):continue
            path=Path(g['sources'][0][1])
            if not path.exists():continue
            with path.open('rb') as f:
                raw=mpyq.MPQArchive(f,listfile=False).read_file('replay.server.battlelobby')
            self.show(decode(raw),g,raw=raw,lib=lib,replay_intro=True)
            return
        raise ValueError('找不到可预览的真人录像')

    def poll(self):
        if not self.config['enabled']:return
        paths=list(self.directory.glob('TempWriteReplay*/replay.server.battlelobby'))
        if not paths:
            self.seen.clear()
            if self.last and self.last[1] is None:
                self.close()
                self.last=self.panel=None
                self.message='等待加载界面'
            return
        path=max(paths,key=lambda p:p.stat().st_mtime_ns)
        st=path.stat()
        token=(st.st_mtime_ns,st.st_size)
        if time.time()-st.st_mtime>120 or self.seen.get(path)==token:return
        if st.st_size>8000000:raise ValueError('大厅文件过大')
        time.sleep(.22)
        raw=path.read_bytes()
        if path.stat().st_mtime_ns!=token[0] or len(raw)!=token[1]:return
        try:lobby=decode(raw)
        except Exception:
            self.close()
            self.panel=self.last=None
            raise
        self.seen[path]=token
        if self.last and self.last[1] is None and self.last[0]==lobby:return
        self.message='正在查询这局的历史战绩'
        self.scan_new()
        if self.config['enabled']:self.show(lobby,raw=raw)

    def run(self):
        while True:
            try:
                try:cmd=self.commands.get(timeout=.65)
                except queue.Empty:cmd=''
                if isinstance(cmd,tuple) and self.last and not self.last[1] and match_id(self.last[0])==cmd[1]:
                    cmd='end'
                if cmd=='config':
                    self.close()
                    if not self.config['enabled']:
                        self.last=self.panel=None
                        self.seen.clear()
                    self.message='等待加载界面' if self.config['enabled'] else '已关闭自动识别'
                    if self.last:self.show(*self.last)
                elif cmd=='demo':self.demo()
                elif isinstance(cmd,str) and cmd.startswith('demo:'):self.demo(cmd[5:])
                elif cmd=='show' and self.last:self.show(*self.last)
                elif cmd=='end':
                    self.close()
                    self.last=self.panel=None
                    self.message='等待加载界面' if self.config['enabled'] else '已关闭自动识别'
                if self.proc and self.proc.poll() is not None:
                    self.close()
                    self.message='浮窗已退出，可在此页查看或重新显示'
                self.poll()
            except Exception as e:
                self.message=str(e)[:220]
                time.sleep(1)
