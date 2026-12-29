"""Windows entry point for a dedicated Colab runtime."""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from cloud import Colab, NAME, validate

FROZEN = getattr(sys, 'frozen', False)
HERE = Path(sys._MEIPASS) / 'windows' if FROZEN else Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = Path(os.environ.get('FLASHCUA_SRC', ROOT / 'flash-src'))
if FROZEN:
    SRC = ROOT
    os.environ['LIVENET_LIB'] = str(ROOT/'livenet.dll')
HOME = Path(os.environ['LOCALAPPDATA']) / 'FlashCUA-Colab'
PREFS = HOME / 'settings.json'
OPTIONS = (60, 15, 30, 120, 240, 0)


def settings():
    import ctypes
    force = FROZEN and bool(ctypes.windll.user32.GetAsyncKeyState(0x10) & 0x8000)
    HOME.mkdir(exist_ok=True, parents=True)
    prefs = json.loads(PREFS.read_text('utf8')) if PREFS.exists() else {}
    if force or '--settings' in sys.argv or not Path(prefs.get('file','')).is_file():
        import tkinter as tk
        from tkinter import filedialog, ttk, messagebox
        win = tk.Tk()
        win.title('FlashCUA · Google Colab')
        win.resizable(False, False)
        ttk.Style(win).configure('.', font=('Microsoft YaHei UI',10))
        box = ttk.Frame(win, padding=20)
        box.pack()
        path = tk.StringVar(value=prefs.get('file',''))
        idle = tk.StringVar(value=str(prefs.get('idle',60)))
        auto = tk.BooleanVar(value=prefs.get('auto',False))
        ttk.Label(box,text='Google 桌面应用 OAuth JSON（保存在仓库外）').grid(sticky='w')
        ttk.Entry(box,textvariable=path,width=55).grid(sticky='ew',row=1,column=0)
        ttk.Button(box,text='选择文件',command=lambda: path.set(filedialog.askopenfilename(
            filetypes=[('OAuth JSON','*.json')]))).grid(row=1,column=1)
        ttk.Label(box,text='空闲后释放实例 · 分钟（0 为永不）').grid(row=2,column=0,sticky='w',pady=12)
        ttk.Combobox(box,textvariable=idle,values=OPTIONS,width=8,state='readonly').grid(row=2,column=1)
        ttk.Checkbutton(box,text='授权后自动创建并部署专用 L4（会消耗自己的 Colab 额度）',
                        variable=auto).grid(row=3,columnspan=2,sticky='w')
        ttk.Label(box,text='点击麦克风后，云端模式将音频发送到自己的 Colab 实例。').grid(row=10,columnspan=2,sticky='w',pady=(10,0))
        asr = tk.StringVar(value=prefs.get('asr',''))
        models = tk.StringVar(value=prefs.get('models',''))
        ttk.Separator(box).grid(row=4,columnspan=2,sticky='ew',pady=14)
        ttk.Label(box,text='默认用 Colab CPU 听写 · 可选配置本地 SenseVoiceSmall').grid(row=5,columnspan=2,sticky='w')
        def choose(var,folder=False):
            value = filedialog.askdirectory() if folder else filedialog.askopenfilename(filetypes=[('Python','python.exe')])
            if value:
                var.set(value)
        ttk.Entry(box,textvariable=asr,width=55).grid(row=6,column=0,sticky='ew',pady=4)
        ttk.Button(box,text='选择 Python',command=lambda: choose(asr)).grid(row=6,column=1)
        ttk.Entry(box,textvariable=models,width=55).grid(row=7,column=0,sticky='ew')
        ttk.Button(box,text='模型目录',command=lambda: choose(models,True)).grid(row=7,column=1)
        ttk.Button(box,text='清空本地配置',command=lambda: (asr.set(''),models.set(''))).grid(row=8,column=0,sticky='w',pady=6)
        saved = []
        def save():
            try:
                p = Path(path.get()).resolve()
                if p.is_relative_to(ROOT):
                    raise ValueError('请把凭据移到仓库外')
                validate(json.loads(p.read_text('utf-8-sig')))
            except Exception:
                messagebox.showerror('配置未完成','请选择仓库外有效的 Google 桌面 OAuth JSON。')
                return
            if asr.get() or models.get():
                if not Path(asr.get()).is_file() or Path(asr.get()).name.lower()!='python.exe' or not Path(models.get()).is_dir() or not models.get():
                    messagebox.showerror('配置未完成','请同时选择 FunASR 的 python.exe 和模型目录，或清空本地配置。')
                    return
            prefs.update(asr=asr.get(),models=models.get(),file=str(p),idle=int(idle.get()),auto=auto.get())
            PREFS.write_text(json.dumps(prefs),'utf8')
            saved.append(True)
            win.destroy()
        def shutdown():
            if '--shutdown' not in sys.argv:
                sys.argv.append('--shutdown')
            save()
        ttk.Button(box,text='仅关闭云端实例…',command=shutdown).grid(row=9,column=0,sticky='w',pady=(16,0))
        ttk.Button(box,text='保存并连接',command=save).grid(row=9,column=1,pady=(16,0))
        win.mainloop()
        if not saved:
            sys.exit()
    if (type(prefs.get('idle')) is not int or prefs['idle'] not in OPTIONS
            or type(prefs.get('auto')) is not bool):
        sys.exit('请重新运行设置')
    config = json.loads(Path(prefs['file']).read_text('utf-8-sig'))
    validate(config)
    return prefs, config


def deploy(api, prefs):
    minutes = prefs['idle']
    if not prefs['auto']:
        status = api.run("from pathlib import Path; print(Path('/content/.flashcua-ready').exists())")
        if status != 'True':
            raise ValueError('实例尚未部署，请在设置中启用自动部署')
    else:
        print('正在部署或复用 FlashCUA。首次需下载模型，源码编译可能超过一小时。',flush=True)
        script = (ROOT/'deploy.sh').read_text('utf8')
        watch = (ROOT/'runtime.py').read_text('utf8')
        status = api.run(f"""
import subprocess, sys, importlib
from pathlib import Path
Path('/content/flash_idle.py').write_text({watch!r})
sys.path.insert(0,'/content')
import flash_idle
importlib.reload(flash_idle)
ready = Path('/content/.flashcua-ready')
ready.unlink(missing_ok=True)
flash_idle.arm({minutes}, deploying=True)
log = Path('/content/flashcua-deploy.log')
try:
    with log.open('w') as out:
        rc = subprocess.run(['bash','-c',{script!r}], stdout=out, stderr=subprocess.STDOUT, timeout=10800).returncode
    if rc == 0:
        ready.touch()
        print('READY')
    else:
        print(log.read_text(errors='replace')[-1200:])
finally:
    flash_idle.arm({minutes})
""")
        if not status.endswith('READY'):
            print('完整日志位于 /content/flashcua-deploy.log')
            raise RuntimeError('部署失败，可重新运行或使用关闭实例脚本')
    print('准备 Colab CPU 语音引擎…',flush=True)
    asr = (HERE/'cloud_speech.py').read_text('utf8')
    setup = (HERE/'speech_setup.sh').read_text('utf8')
    status = api.run(f'''
import subprocess, pathlib
d = pathlib.Path('/content/flash-speech')
d.mkdir(exist_ok=True)
(d/'cloud_speech.py').write_text({asr!r})
with (d/'setup.log').open('w') as log:
    rc = subprocess.run(['bash','-c',{setup!r}], stdout=log, stderr=subprocess.STDOUT).returncode
print('ASR_OK' if rc==0 else 'ASR_FAIL')
''')
    if not status.endswith('ASR_OK'):
        print('云端语音加载失败，可在右键菜单选择已配置的本地 SenseVoice，或使用键盘。')
    code = (HERE/'colab_bridge.py').read_text('utf8')
    result = api.run(f"""import sys, ipykernel
sys.path.insert(0,'/content')
import flash_idle
flash_idle.arm({minutes})
{code}
print('KERNEL='+pathlib.Path(ipykernel.get_connection_file()).stem.removeprefix('kernel-'))""")
    if 'KERNEL=' not in result:
        raise RuntimeError('未取得内核 ID')
    info = api.call('get_runtime',name=NAME)['connectionInfo']
    return dict(url=info['url'],token=info['token'],kid=result.split('KERNEL=')[-1].strip(),
                key=secrets.token_hex(24))


def main():
    prefs, config = settings()
    if prefs.get('asr'):
        os.environ.update(FLASHCUA_ASR_PYTHON=prefs['asr'], FLASHCUA_ASR_MODELS=prefs['models'],
                          FLASHCUA_ASR_DIR=str(HERE))
    if FROZEN:
        os.environ['LIVE_RUN'] = str(HOME/'runs')
    api = Colab(config)
    lock = threading.Lock()
    def control(minutes):
        with lock:
            if minutes == -1:
                api.call('delete_runtime', name=NAME)
                if api.existing():
                    raise RuntimeError('请再次检查实例状态')
                return dict(text='Colab 实例已释放，请退出助手')
            if minutes not in OPTIONS:
                raise ValueError()
            api.run(f'import flash_idle; flash_idle.arm({minutes})')
            prefs['idle'] = minutes
            PREFS.write_text(json.dumps(prefs),'utf8')
            label = f'{minutes} 分钟' if minutes else '永不自动关闭'
            return dict(text='Colab 空闲设置已更新 · '+label, label=label)
    if '--shutdown' in sys.argv:
        if not api.existing():
            print('专用实例未运行')
            return
        if input('将删除 flashcua-l4 及其临时文件，输入 YES 确认 ') == 'YES':
            print(control(-1)['text'])
        return
    os.chdir(SRC)
    sys.path.insert(0,str(SRC/'live'))
    import panel, wire
    native = ROOT if FROZEN else SRC/'.target/release'
    if not all((native/n).is_file() for n in ('LivePanel.exe','livenet.dll','livecapture.dll')):
        raise ValueError('请先完成本地编译')
    api.ensure(prefs['auto'])
    try:
        conf = deploy(api,prefs)
    except BaseException:
        print('请检查云端实例。按住 Shift 重新启动可手动释放。')
        raise
    os.environ.update(LIVE_KEY=conf['key'], FLASHCUA_ASR_DIR=os.getenv('FLASHCUA_ASR_DIR',str(HERE)),
                      FLASHCUA_IDLE=str(prefs['idle']))
    panel.cloud_handler = control
    connect = wire.Net.connect
    def warm(self, relay):
        link = connect(self,relay)
        time.sleep(1.5)
        return link
    wire.Net.connect = warm
    child = [sys.executable, '--bridge'] if FROZEN else [sys.executable,'-u',HERE/'bridge.py']
    proc = subprocess.Popen(child, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE,text=True)
    try:
        proc.stdin.write(json.dumps(conf)+'\n')
        proc.stdin.flush()
        for line in proc.stdout:
            if line.startswith('READY '):
                break
        else:
            raise ConnectionError('通道建立失败，请重启客户端')
        def mic(data):
            proc.stdin.write(('on '+str(data['epoch']) if data['enabled'] else 'off')+'\n')
            proc.stdin.flush()
        def drain(events):
            def read():
                for line in proc.stdout:
                    if line.startswith('ASR '):
                        epoch,kind,text = json.loads(line[4:])
                        events.put(('voice_reply',dict(epoch=epoch,what=kind,text=text)))
                events.put(('voice_reply',dict(epoch=-1,what='error',text='通道已断开')))
            threading.Thread(target=read,daemon=True).start()
        panel.mic_handler = mic
        panel.mic_listen = drain
        return panel.main(['--relay','127.0.0.1:19002'])
    finally:
        proc.terminate()


if __name__ == '__main__':
    if '--bridge' in sys.argv:
        import bridge
        sys.exit(0)
    if FROZEN and '--self-check' in sys.argv:
        import tkinter, panel, wire, win32gui, win32event, websocket, win32desk, cli
        import sounddevice, voice_client
        opus = voice_client.Encoder()
        assert len(opus.encode(bytes(3200))) == 5
        opus.close()
        from tkinter import ttk
        root = tkinter.Tk()
        root.withdraw()
        ttk.Button(root,text='检查')
        root.destroy()
        wire.Net(cli.library())
        win32desk.native()
        for f in (ROOT/'deploy.sh', ROOT/'runtime.py', ROOT/'LivePanel.exe', ROOT/'prompt.txt',
                  HERE/'sensevoice.py', HERE/'colab_bridge.py', HERE/'cloud_speech.py', HERE/'speech_setup.sh'):
            assert f.stat().st_size > 0
        print('FlashCUA offline check OK')
        sys.exit(0)
    if FROZEN:
        print('FlashCUA · 按住 Shift 启动可重新设置。请保留此窗口。', flush=True)
    try:
        sys.exit(main())
    except Exception as exc:
        print('连接或部署未完成',type(exc).__name__)
        if type(exc) in (RuntimeError,ValueError,ConnectionError):
            print(str(exc))
        if FROZEN:
            input('按回车退出。按住 Shift 重新启动可修改设置或关闭实例。')
        sys.exit(1)
