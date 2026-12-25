"""Build the source and Windows archives from an explicit input list."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]

VERSION = (ROOT / 'version.txt').read_text(encoding='ascii').strip()
if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', VERSION):
    raise ValueError('Invalid release version')
OUT = ROOT / 'release' / ('v' + VERSION)
ENGINE = ROOT / '.build/python'
BRIDGE = 'vendor/HeroesDecode/tools/net10.0/any'
BACKEND = """
    app.py reader.py migration.py live.py chat.py postgame.py choose_folder.py tag_editor.py
    updater.py launcher.py i18n.py project_paths.py
""".split()
BACKEND += ['situation/'+n for n in '''
    __init__.py service.py stream.py brief.py hud.py
    model/rules.json model/create.txt model/convert.txt model/travel.txt model/more45_broad.txt
    model/more45_push.txt model/surv.npy model/surv_new.npy
'''.split()]
BACKEND += ['situation/core/'+n for n in '''
    __init__.py balance.py beacons.py camps.py columns.py defences.py details.py engine.py events.py features.py fields.py forecast.py geometry.py gridops.py guards.py journal.py lanes.py ledger.py levels.py lifetime.py maps.py matrix.py objectives.py opportunities.py opportunity_time.py performance.py position.py predict.py pricing.py recent.py resources.py rounding.py scores.py spawns.py special.py stages.py state.py team.py timers.py tracker.py values.py weights.py
'''.split()]
WEB = 'index.html app.js style.css i18n.js favicon.ico'.split()
WEB += ['situation/'+n for n in 'analysis.html analysis.js overlay.html overlay.js widget.html widget.js poll.js strip.js'.split()]
OBS = 'obs.html obs.js obs-scenes.js obs-tracks.js obs.css'.split()
PROGRAM = {
    'version.txt': 'version.txt',
    **{n: 'src/backend/'+n for n in BACKEND},
    **{n: 'src/web/'+n for n in WEB},
    **{n: 'src/web/obs/'+n for n in OBS},
    **{n: 'src/resources/'+n for n in ('heroes.json', 'en.json', 'releases.json', 'hero-portraits.json', 'hero-attributes.json')},
}
NOTICES = ['licenses/' + name + '.txt' for name in (
    'numpy', 'LightGBM', 'heroprotocol', 'six', 'mpyq', 'HeroesDecode', 'Heroes.MpqTool', 'Heroes.StormReplayParser',
    'heroes-images')]
COMMON = ['LICENSE', 'THIRD_PARTY.md', 'CHANGELOG.md', '启动风暴小本本.cmd', 'Start Storm Notebook.cmd', 'docs/使用指南.md', 'docs/User-Guide.md', *NOTICES]
# Only reviewed captures made with fictional data can enter the source archive.
PREVIEWS = {
    'docs/brief.en.png': '1620e47ced5a6c6a6a54793fe6f9de3bf63df8a8250939ef60943341334650f9',
    'docs/pregame.en.png': '1764936cbe6f0411fe3c2c5e37b31e1cf53ab8593255a6959f60f4310068e53c',
    'docs/broadcast.en.png': 'a0a08c9ecc46caa65f63c98bda7c813d8d5cd6a0ba1a85c9b755ad522d3afe41',
    'docs/brief.png': 'bac1b057412e619cbcd450717f0179c098a39a80b108e3d5f2d625789b3ab456',
    'docs/pregame.jpg': 'db026533d95d55cc902dd4b8af44176cf550d14125d50ef33e04cc376ac8cf62',
    'docs/broadcast.jpg': 'e0c98051ed7c5df7d379ac39fb2768768ca51c2423ff465ed8937ba0ff88e18e',
}
SOURCE = COMMON + list(PROGRAM.values()) + list(PREVIEWS) + """
    .gitignore .gitattributes requirements.txt README.md README.en.md CONTRIBUTING.md
    src/native/Chat.cs src/native/Lobby.cs src/native/Overlay.cs src/native/ScoreHud.cs src/native/Bridge.csproj
    tools/build_obs_tracks.py tools/build.ps1 tools/release.py tools/python.ps1 tools/extract_msi.py
    tests/smoke.py tests/test_i18n.py tests/test_migration.py tests/test_updates.py
    tests/test_situation.py tests/test_brief.py tests/test_hud.py tests/test_layout.py tests/test_assets.py
""".split()
START = f"""风暴小本本  v{VERSION}  |  Windows x64

右上角选择简体中文或 English，首次导入时也能切换。英文说明见 User Guide.txt。

第一次用
整个解压，双击「启动风暴小本本.cmd」，确认录像文件夹，点「开始导入」。
找不到录像？试试 文档 → Heroes of the Storm → Accounts。
浏览器没打开就自己访问 http://127.0.0.1:18764/ 。

从旧版手动升级
GitHub 下载不便时，也可以从夸克网盘下载 Windows 压缩包。
https://pan.quark.cn/s/69faf75e49cb
新版解压到空目录。保存标签，关掉标签编辑器和旧版黑色窗口，保留旧目录。
从新版启动，点「合并旧版数据」，选旧版启动脚本所在的文件夹，核对预览后点「确认合并」。
已进入主界面，可在「版本更新」找到入口。新版会先备份，再合并。
只有自动合并不可用时，再按「手动更新与数据迁移.txt」向全新空目录手动复制。切勿覆盖已有数据。

平时用
黑色窗口最小化就行。只关网页，后台还会继续跑。要退出就关掉黑色窗口。
左侧「版本更新」可查看版本号和历次更新记录。自动更新默认关闭，开启后新版下次启动生效。
赛前阵容去「对局浮窗」，局中分数去「局势直播」。想回看就点「对局记录 → 查看 → 分析该局」。详细步骤看「使用指南.txt」，这次的改动看 CHANGELOG.md。
按 Ctrl + F7 显示或隐藏本局浮窗，终局自动收起。可在「局势直播」中分别开启浮窗自动显示和 Ctrl + F8 局中简报。两项默认关闭，无需开启直播。
分享给朋友请发原压缩包，自己用过的文件夹里有个人记录。

Copyright (c) 2026 Storm Notebook contributors
程序使用 MIT 许可。随包运行组件按各自的许可使用，详见 THIRD_PARTY.md。
使用或再分发随附的微软组件前，请阅读并同意 program/dotnet/LICENSE.txt 中的条款。
"""


START_EN = f'''Storm Notebook v{VERSION} | Windows x64

Extract the entire ZIP into a writable folder. Run Start Storm Notebook.cmd.
Leave the console running and open http://127.0.0.1:18764/ if needed.
Choose English or Simplified Chinese in the upper right.
Select Documents → Heroes of the Storm → Accounts and click Start import.

Upgrading manually? Close the old version. Choose Merge old library in the
new copy and select the old launcher folder. Keep the original replays.
See User Guide.txt for migration, backups and troubleshooting.

Ctrl + F7 toggles the overlay for this match. It closes at match end. Under Live Analysis, enable automatic display or the Ctrl + F8 match brief. Both are off by default and work with streaming off.
Alt + Shift + H toggles the pregame roster. Close the console to exit.
Only share the original ZIP. Your working folder contains personal data.

Copyright (c) 2026 Storm Notebook contributors. MIT license.
See THIRD_PARTY.md for component licenses. Read and accept the terms in
program/dotnet/LICENSE.txt before using or redistributing Microsoft components.
'''


def files(names):
    return {name: ROOT / name for name in names}


def inference_tree(data):
    """Keep the fields read by situation/core/predict.py in the portable build.

    The source archive retains the original LightGBM exports for contributors.
    """
    fields = {b'objective', b'feature_names', b'Tree', b'num_leaves', b'num_cat',
              b'split_feature', b'threshold', b'decision_type', b'left_child',
              b'right_child', b'leaf_value', b'is_linear'}
    body, end, _ = data.partition(b'end of trees')
    if not end or b'\nTree=0' not in body:
        raise ValueError('Incomplete tree export')
    return b'\n'.join(line for line in body.splitlines() if line.partition(b'=')[0] in fields) + b'\nend of trees\n'


def guide_text(doc):
    link = r'\1 (\2)' if doc.startswith('# Storm Notebook') else r'\1（\2）'
    doc = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)', link, doc)
    return re.sub(r'(?m)^#{1,3} ', '', doc.replace('**', '').replace('`', '')).encode('utf-8-sig')


def migration_note(doc):
    heading = '## 手动更新与数据迁移'
    _, found, body = doc.partition(heading)
    if not found or '\n## ' not in body:
        raise ValueError('Missing manual migration section in the user guide')
    return guide_text('# 风暴小本本 · ' + heading[3:] + body.split('\n## ', 1)[0].rstrip() + '\n')


def hero_assets():
    return {p.relative_to(ROOT).as_posix(): p for p in (ROOT / 'assets/heroes').rglob('*.png')}


def windows(deps=None):
    result = files(COMMON)
    result['先看这里.txt'] = START.encode('utf-8-sig')
    doc = result.pop('docs/使用指南.md').read_text(encoding='utf8')
    result['CHANGELOG.md'] = result['CHANGELOG.md'].read_bytes().replace(
        'docs/使用指南.md'.encode(), '使用指南.txt'.encode())
    english = result.pop('docs/User-Guide.md').read_text(encoding='utf8')
    result['Start Here.txt'] = START_EN.encode('utf-8-sig')
    result['User Guide.txt'] = guide_text(english.replace('[简体中文](使用指南.md)', '使用指南.txt'))
    result['使用指南.txt'] = guide_text(doc.replace('[English](User-Guide.md)', 'User Guide.txt'))
    result['手动更新与数据迁移.txt'] = migration_note(doc)
    app = {name: ROOT / path for name, path in PROGRAM.items()}
    app.update(dependencies() if deps is None else deps)
    app.update(hero_assets())
    app['Overlay.exe'] = app.pop('vendor/Overlay.exe')
    app['portable.flag'] = b'StormNotebook'
    result.update({'program/'+name: file for name,file in app.items()})
    return result


def source(deps):
    """Run the editable files in place. Only the portable build uses program/."""
    return {**files(SOURCE), **deps}


def dependencies():
    """One allowlist for both archives. Never copy a developer's whole vendor tree."""
    app = files(['vendor/Overlay.exe', 'vendor/mpyq.py', 'vendor/six.py'])
    for name in ('Chat.dll','Lobby.dll','Heroes.StormReplayParser.dll','Heroes.MpqTool.dll'):
        app[f'{BRIDGE}/{name}'] = ROOT / BRIDGE / name
    for helper in ('Chat','Lobby'):
        app[f'{BRIDGE}/{helper}.runtimeconfig.json'] = (
            b'{"runtimeOptions":{"tfm":"net10.0","framework":{"name":"Microsoft.NETCore.App","version":"10.0.0"}}}')
    protocol = ROOT / 'vendor/heroprotocol'
    versions = [p for p in protocol.glob('versions/protocol*.py') if re.fullmatch(r'protocol\d+\.py',p.name)]
    if len(versions) != 336 or protocol/'versions/protocol91756.py' not in versions:
        raise ValueError('Expected 336 replay protocols from heroprotocol 2.55.4.91756')
    for file in [protocol/'__init__.py', protocol/'decoders.py', *versions]:
        app[file.relative_to(ROOT).as_posix()] = file
    for name in 'LICENSE.txt python.exe pythonw.exe python3.dll python313.dll vcruntime140.dll vcruntime140_1.dll'.split():
        app['runtime/'+name] = ENGINE / name
    for file in ENGINE.rglob('*'):
        if not file.is_file():
            continue
        rel = file.relative_to(ENGINE)
        if any(p in {'site-packages','__pycache__','idlelib','turtledemo','demos','ensurepip','test','tests','__phello__'} for p in rel.parts):
            continue
        if file.name in {'__hello__.py', 'turtle.py'} or file.name.startswith('tcltest-'):
            continue
        if ((rel.parts[0]=='Lib' and file.suffix=='.py') or
            (rel.parts[0]=='DLLs' and file.suffix in {'.dll','.pyd'}) or
            (rel.parts[0]=='tcl' and rel.parts[1] in {'tcl8.6','tk8.6','tcl8','reg1.3','dde1.4'}
             and file.suffix in {'','.tcl','.tm','.dll','.msg','.enc','.terms','.gif','.xbm'})):
            app['runtime/'+rel.as_posix()] = file
    packages = ENGINE / 'Lib/site-packages'
    if not (packages/'numpy-2.3.5.dist-info/METADATA').exists():
        packages = ROOT/'vendor'
    if not (packages/'numpy-2.3.5.dist-info/METADATA').exists():
        raise RuntimeError('Prepare NumPy 2.3.5 for Python 3.13 x64 before packaging.')
    for name in ('numpy','numpy.libs'):
        for file in (packages/name).rglob('*'):
            rel = file.relative_to(packages)
            if file.name in {'conftest.py','print_coercion_tables.py'} or any(
                    p in {'__pycache__','tests','_examples','_pyinstaller','doc'} for p in rel.parts):
                continue
            if file.suffix == '.pyd' and file.name.split('.')[0].endswith('_tests'):
                continue
            if file.is_file() and file.suffix.lower() in ('.py','.pyd','.dll','.ini','.csv'):
                app['runtime/Lib/site-packages/'+rel.as_posix()] = file
    # NumPy's wheel records its CI machine's temporary paths for show_config().
    # Suppress only those diagnostic strings in the portable copy.
    config = 'runtime/Lib/site-packages/numpy/__config__.py'
    if app[config].is_symlink():
        raise ValueError('Refusing linked NumPy configuration')
    app[config] = re.sub(rb'r"[A-Za-z]:[\\/][^"\r\n]*"', b'""', app[config].read_bytes())
    net = Path(os.environ['ProgramFiles']) / 'dotnet'
    fx = 'shared/Microsoft.NETCore.App'
    version = max((p for p in (net / fx).glob('10.0.*') if re.fullmatch(r'10\.0\.\d+',p.name)),
                  key=lambda p: int(p.name.rsplit('.',1)[-1]))
    for name in ('LICENSE.txt','ThirdPartyNotices.txt','dotnet.exe',f'host/fxr/{version.name}/hostfxr.dll'):
        app['dotnet/'+name] = net / name
    for file in version.iterdir():
        if file.suffix=='.dll' or file.name in ('Microsoft.NETCore.App.deps.json','Microsoft.NETCore.App.runtimeconfig.json'):
            app['dotnet/'+file.relative_to(net).as_posix()] = file
    return app


def audit(name, data):
    if name in PREVIEWS and hashlib.sha256(data).hexdigest() != PREVIEWS[name]:
        raise ValueError('Check preview for personal data before updating its hash: '+name)
    if re.search(r'(?i)(?:^|/)(?:data|accounts|__pycache__|\.git|\.updates)/|\.(?:sqlite.*|db|stormreplay|pdb|pem|key|pfx|pyc|log|bak|mp4|zip)$',name):
        raise ValueError('Private or unnecessary file: '+name)
    for needle in (str(Path.home()),str(ROOT)):
        for enc in ('utf8','utf-16-le'):
            if needle.encode(enc) in data:
                raise ValueError('Local path in '+name)
    if b'SQLite format 3\x00' == data[:16]:
        raise ValueError('Database in '+name)
    if re.search(rb'(?i)\d+-Hero-\d+-\d+|[A-Z]:[\\/]Users[\\/]|gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{30,}|-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----', data):
        raise ValueError('Personal identifier or secret in '+name)


def check_source(z):
    """Verify the extracted build with its own interpreter and no user site packages."""
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        z.extractall(tmp)
        root = Path(tmp) / 'StormNotebook'
        subprocess.run([root/'runtime/python.exe', '-E', '-s', '-B', '-X', 'utf8',
                        'tests/smoke.py', '--bundled'], cwd=root, check=True, timeout=60)


def archive(kind, entries):
    path=OUT / f'StormNotebook-v{VERSION}-{kind}.zip'
    tmp=path.with_suffix('.part')
    with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name, source in sorted(entries.items()):
            if isinstance(source,bytes):
                data=source
            else:
                if source.is_symlink():
                    raise ValueError('Refusing linked source: '+name)
                data=source.read_bytes()
            if name.endswith('.cmd'):
                data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            audit(name,data)
            if name.startswith('program/situation/model/') and name.endswith('.txt'):
                data = inference_tree(data)
            info=zipfile.ZipInfo('StormNotebook/'+name,(2026,1,1,0,0,0))
            info.create_system=0
            info.external_attr=0x20
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() or len(z.namelist())!=len(entries):
            raise RuntimeError('Archive check failed')
        if kind == 'source' or kind.endswith('-source'):
            check_source(z)
    tmp.replace(path)
    print(path.name,len(entries),path.stat().st_size)
    return path


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    deps=dependencies()
    portable=windows(deps)
    archives=[archive('source',{**source(deps),**hero_assets()}),archive('windows-x64',portable)]
    (OUT/'SHA256SUMS.txt').write_text(''.join(
        hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in archives),encoding='ascii')
    (OUT/'User-Guide.md').write_bytes((ROOT/'docs/User-Guide.md').read_bytes())
    (OUT/'使用指南.md').write_bytes((ROOT/'docs/使用指南.md').read_bytes())
    (OUT/'手动更新与数据迁移.txt').write_bytes(portable['手动更新与数据迁移.txt'])
