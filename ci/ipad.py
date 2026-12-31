#!/usr/bin/env python3
"""用苹果自带的 safaridriver 控制 iPad 模拟器里的 Safari：每一关打开、等它就绪、点几下、拖一笔、拍照、收报错。
用法：python3 ipad.py <网址> [关卡,关卡]"""
import sys, json, time, base64, subprocess, urllib.request, urllib.error, os, re
URL = sys.argv[1].rstrip('/') + '/'; WANT = [s for s in (sys.argv[2] if len(sys.argv) > 2 else '').split(',') if s]; P = 4723; os.makedirs('shots', exist_ok=True)
def call(m, path, body=None, to=120):
    q = urllib.request.Request(f'http://127.0.0.1:{P}{path}', None if body is None else json.dumps(body).encode(), {'Content-Type': 'application/json'}, method=m)
    try: return json.load(urllib.request.urlopen(q, timeout=to))['value']
    except urllib.error.HTTPError as e: raise RuntimeError(path + ' ' + e.read().decode()[:400])
def sim(*a, to=600):
    try: q = subprocess.run(['xcrun', 'simctl', *a], capture_output=True, text=True, timeout=to); return q.stdout + q.stderr
    except subprocess.TimeoutExpired: return '超时 ' + ' '.join(a)
# 先把 iPad 整个开好、Safari 先暖一次，再去连：冷启动时遥控会连不上
devs = re.findall(r'^\s+(iPad[^\n]*?) \(([0-9A-F-]{36})\)', sim('list', 'devices', 'available'), re.M)
name, UD = next((x for k in ('iPad Pro 13', 'iPad Pro 11', 'iPad') for x in devs if x[0].startswith(k))); print('用', name, UD, flush=True)
t0 = time.time(); sim('boot', UD); sim('bootstatus', UD, '-b', to=900); print('开机', round(time.time() - t0), '秒', flush=True)
subprocess.run(['open', '-a', 'Simulator', '--args', '-CurrentDeviceUDID', UD]); time.sleep(15)
print(sim('openurl', UD, 'https://example.com')); time.sleep(45)
d = subprocess.Popen(['safaridriver', '-p', str(P)]); time.sleep(3); bad = 0; rep = {}; S = None
CAP = {'browserName': 'Safari', 'platformName': 'iOS', 'safari:useSimulator': True, 'safari:deviceUDID': UD}
try:
    for k in range(4):
        try: S = '/session/' + call('POST', '/session', {'capabilities': {'alwaysMatch': CAP}}, 400)['sessionId']; break
        except Exception as e: print('遥控没连上，再试', str(e)[:300], flush=True); time.sleep(30)
    if not S:                                                                       # 遥控一直连不上：直接在模拟器里打开网址，每关等一会儿拍两张（看得见画面，收不到报错）
        for m in WANT or 'home learn roll car paint licence monster finale track studio rocket robot chip keys orders herd bridge album'.split():
            sim('openurl', UD, URL + '?m=' + m + '&seed=1'); time.sleep(75 if not rep else 35); sim('io', UD, 'screenshot', f'shots/{m}-1.png'); time.sleep(5); sim('io', UD, 'screenshot', f'shots/{m}-2.png'); rep[m] = {'shot': True}; print(m, '拍了', flush=True)
        raise SystemExit(0)
    js = lambda s, *a: call('POST', S + '/execute/sync', {'script': s, 'args': list(a)})
    shot = lambda n: open(f'shots/{n}.png', 'wb').write(base64.b64decode(call('GET', S + '/screenshot')))
    def touch(pts, ms=0):
        A = [{'type': 'pointerMove', 'duration': 0, 'x': int(pts[0][0]), 'y': int(pts[0][1])}, {'type': 'pointerDown', 'button': 0}]
        for x, y in pts[1:]: A.append({'type': 'pointerMove', 'duration': 40, 'x': int(x), 'y': int(y)})
        A += [{'type': 'pause', 'duration': ms or 60}, {'type': 'pointerUp', 'button': 0}]
        call('POST', S + '/actions', {'actions': [{'type': 'pointer', 'id': 'f1', 'parameters': {'pointerType': 'touch'}, 'actions': A}]})
    if WANT and WANT[0] == 'sound':                                                  # 对照：同一台机器上，简单网页（不抢手指 / 抢手指 / 前几下不抢）和游戏，各摸几下，看声音开没开
        LOG = """window.__n = {}; window.__st = []; for (const k of ["pointerdown","pointerup","touchstart","touchend","click"]) addEventListener(k, e => { __n[k] = (__n[k] || 0) + 1; }, true);
          window.__go = () => { if (!window.__a) { window.__a = new AudioContext(); __a.onstatechange = () => __st.push(__a.state); } const o = __a.createOscillator(); o.connect(__a.destination); o.start(); o.stop(__a.currentTime + .1); if (__a.state !== 'running') __a.resume().then(() => __st.push('ok'), e => __st.push(String(e))); };"""
        READ = 'const a = window.__a || (window.G && G.audio.ctx); return {n: window.__n, st: window.__st, state: a && a.state, t: a && a.currentTime, been: navigator.userActivation && navigator.userActivation.hasBeenActive}'
        def taps(name, n=3):
            for k in range(n):
                try: c0 = js('return (__n.touchend || 0)')
                except Exception: c0 = 0
                touch([(400, 600)]); t = time.time()
                while time.time() - t < 45 and js('return (__n.touchend || 0)') <= c0: time.sleep(1)
                time.sleep(5); print('对照', name, k + 1, json.dumps(js(READ), ensure_ascii=False), flush=True)
        for name, extra in (('简单网页，不抢手指', ''),
                            ('简单网页，抢手指', 'for (const k of ["touchstart","pointerdown"]) addEventListener(k, e => e.preventDefault(), {passive: false});')):
            call('POST', S + '/url', {'url': 'https://example.com/?' + str(len(extra))}); time.sleep(20)
            js(LOG + 'addEventListener("touchend", __go, true);' + extra); taps(name)
        for u in (WANT[1:] and [URL + WANT[1] + '/'] or [URL]):
            call('POST', S + '/url', {'url': u + '?m=roll&seed=1'}); t0 = time.time()
            while time.time() - t0 < 240 and not js('return !!(window.G && G.sceneReady)'): time.sleep(2)
            js(LOG); time.sleep(8); taps('游戏 ' + u[-12:], 4)
        shot('sound'); raise SystemExit(0)
    call('POST', S + '/url', {'url': URL}); t0 = time.time(); info = {}
    while time.time() - t0 < 180:
        try: info = js('return window.G ? {ready: !!G.sceneReady, scene: G.scene && G.scene.id, w: innerWidth, h: innerHeight, dpr: devicePixelRatio, ua: navigator.userAgent, scenes: Object.keys(G.scenes || {})} : {}')
        except Exception as e: info = {'err': str(e)}
        if info.get('ready'): break
        time.sleep(2)
    print('首页', round(time.time() - t0), '秒', json.dumps(info, ensure_ascii=False)[:600]); shot('00-first'); time.sleep(4); shot('01-first')
    L = WANT or info.get('scenes') or ['home']
    for m in L:
        try:
            call('POST', S + '/url', {'url': URL + '?m=' + m + '&seed=1'}); t0 = time.time(); ok = False
            while time.time() - t0 < 120:
                if js('return !!(window.G && G.sceneReady)'): ok = True; break
                time.sleep(1.5)
            js('window.__e = []; addEventListener("error", e => __e.push(String(e.message))); addEventListener("unhandledrejection", e => __e.push(String(e.reason)));')
            time.sleep(5); shot(m + '-1'); W, H = info.get('w', 1024), info.get('h', 768)
            touch([(W * .5, H * .5)]); time.sleep(2); touch([(W * (.35 + i * .02), H * (.55 - (i % 5) * .02)) for i in range(16)]); time.sleep(4); shot(m + '-2')
            r = js('return {scene: G.scene && G.scene.id, errs: window.__e, lost: !!G.lost, lv: G.lv, fps: Math.round(G.stats.fps || 0), audio: G.audio.ctx && G.audio.ctx.state}'); r['load'] = round(time.time() - t0); r['ok'] = ok; rep[m] = r; bad += (not ok) + bool(r['errs'])
        except Exception as e: rep[m] = {'ok': False, 'err': str(e)[:300]}; bad += 1
        print(m, json.dumps(rep[m], ensure_ascii=False), flush=True)
finally:
    json.dump(rep, open('shots/report.json', 'w'), ensure_ascii=False, indent=1)
    try: S and call('DELETE', S)
    except Exception: pass
    d.terminate()
print('有问题的', bad); sys.exit(1 if bad else 0)
