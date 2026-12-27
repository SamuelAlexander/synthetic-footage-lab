#!/usr/bin/env python3
"""Have HappyWan on Runway paint real-looking people and things over a layout. A real run costs money.

    repaint.py take OUT.mp4 PROMPT.txt LAYOUT.mp4 SECONDS [PICTURE.png ...] --log SPEND.tsv --limit USD [--size 720|1080|480] [--buy]
    repaint.py sheet NAME OUT.png CAST.txt --log SPEND.tsv --limit USD [--buy]      a reference sheet of a made-up person or a thing, $0.01
    repaint.py --selftest                                                           proves the refusals, sends nothing

Without --buy it checks your input, prints the price and sends nothing. With --buy it sends the job and you pay for it.
It refuses a run that would take the log past --limit (your budget for the whole project), or an OUT that exists already.
Price, read 26 Dec 2026: 720p 10 credits a second out and 10 in, 1080p 20 and 20, 480p 5 and 5; 1 credit = $0.01. Check it before you buy:
https://docs.dev.runwayml.com/guides/pricing/    SECONDS: 2 to 45, whole.
Prompts call the layout "Video 1" and the pictures "Image 1", "Image 2" in the order given. No seed: the same input gives another clip.
Writes OUT, OUT.json (the request, without the key) and a line in the log. The key comes from the environment: RUNWAYML_API_SECRET.
Needs Python 3.9 or newer and ffprobe (part of ffmpeg). No other packages.
"""
import contextlib, io, json, mimetypes, os, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid
BASE, VERSION = "https://api.dev.runwayml.com", "2024-11-06"
RATE = {"480": ("auto_480p", 5), "720": ("1280:720", 10), "1080": ("1920:1080", 20)}


def key():
    return (os.environ.get("RUNWAYML_API_SECRET") or sys.exit("RUNWAYML_API_SECRET is not set")).strip()


def req(method, path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method, headers={"Authorization": "Bearer " + key(), "X-Runway-Version": VERSION, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=120) as f: b = f.read(); return json.loads(b) if b else {}
    except urllib.error.HTTPError as e: sys.exit(f"HTTP {e.code} on {method} {path}: {e.read().decode(errors='replace')[:800]}")


def upload(path):
    u = req("POST", "/v1/uploads", {"filename": os.path.basename(path), "type": "ephemeral"}); b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (u.get("fields") or {}).items()]
    parts += [f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{os.path.basename(path)}"\r\nContent-Type: {mimetypes.guess_type(path)[0] or "video/mp4"}\r\n\r\n'.encode() + open(path, "rb").read() + b"\r\n", f"--{b}--\r\n".encode()]
    with urllib.request.urlopen(urllib.request.Request(u["uploadUrl"], data=b"".join(parts), method="POST", headers={"Content-Type": f"multipart/form-data; boundary={b}"}), timeout=600): pass
    return u["runwayUri"]


def length(path): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout)


def spent(log):                                     # the last line of a task counts: first the estimate, then the real cost
    rows = {}
    for line in open(log) if os.path.exists(log) else []:
        p = line.rstrip("\n").split("\t")
        if len(p) >= 4 and p[0] != "time" and line[0] != "#": rows[p[2]] = float(p[3])
    return sum(rows.values())


def note(log, task, out, usd, text):
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True); new = not os.path.exists(log)
    with open(log, "a") as f: f.write(("time\tout\ttask\tusd\tnote\n" if new else "") + f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{os.path.basename(out)}\t{task}\t{usd:.4f}\t{text}\n")


def send(path, body, out, usd, log, limit, files=(), buy=False):
    """The guards, then the run. files: [(where in body, path)], uploaded only after every guard passed."""
    if os.path.exists(out): sys.exit(f"{out} exists; a second take needs its own name")
    if spent(log) + usd > limit + 1e-9: sys.exit(f"refused: ${spent(log):.2f} spent + ${usd:.2f} would pass the limit of ${limit:.2f}; nothing sent")
    if not buy: print("nothing sent; add --buy to pay for it"); return
    shown = json.loads(json.dumps(body))
    for put, p in files: put(body, upload(p)); put(shown, os.path.basename(p))
    t0 = time.time(); task = req("POST", path, body)["id"]; note(log, task, out, usd, "started"); print("task", task, f"${usd:.2f}", flush=True)
    while True:
        time.sleep(6); st = req("GET", f"/v1/tasks/{task}")
        if st.get("status") in ("SUCCEEDED", "FAILED", "CANCELLED", "CANCELED"): break
        if time.time() - t0 > 1800: sys.exit(f"{task} still running after 30 min; it is booked, look again later and do not send it twice")
    c = (st.get("cost") or {}).get("credits"); usd = usd if c is None else c / 100; note(log, task, out, usd, f"{st['status']} in {time.time() - t0:.0f} s")
    json.dump(dict(ai_generated=True, request=shown, status=st["status"], failure=st.get("failure"), usd=usd), open(out + ".json", "w"), indent=1)
    if st["status"] != "SUCCEEDED": sys.exit(f"{st['status']}: {st.get('failureCode')} {st.get('failure')}")
    urllib.request.urlretrieve(st["output"][0], out); print(f"wrote {out}, ${usd:.2f}; ${spent(log):.2f} of ${limit:.2f} spent")


def take(out, prompt, layout, secs, pics, log, limit, size, buy):
    ratio, rate = RATE[size]; have = length(layout); usd = rate * (secs + have) / 100; text = open(prompt).read().strip()
    if not 2 <= secs <= 45: sys.exit("SECONDS must be 2 to 45")
    if abs(have - secs) > .1: sys.exit(f"the layout is {have:.2f} s and the take {secs} s; make them the same, or the timing is lost")
    if "Video 1" not in text: sys.exit('the prompt never names "Video 1"')
    gone = [p for p in pics if not os.path.exists(p)]
    if gone: sys.exit(f"no such picture: {', '.join(gone)}")
    miss = [i + 1 for i in range(len(pics)) if f"Image {i + 1}" not in text]
    if miss: sys.exit(f"the prompt never names Image {miss}")
    print(f"{secs} s at {size}p, {len(pics)} pictures, prompt of {len(text)} characters: ${usd:.2f}; ${spent(log):.2f} of ${limit:.2f} spent so far")
    body = {"model": "happywan", "promptText": text, "ratio": ratio, "duration": secs, "referenceVideos": [{"type": "video", "uri": ""}]}
    if pics: body["references"] = [{"uri": ""} for _ in pics]
    def video(b, u): b["referenceVideos"][0]["uri"] = u
    def pic(i): return lambda b, u: b["references"][i].update(uri=u)
    send("/v1/text_to_video", body, out, usd, log, limit, [(video, layout)] + [(pic(i), p) for i, p in enumerate(pics)], buy)


def sheet(who, out, cast, log, limit, buy):
    L = open(cast).read().splitlines(); rows = dict(l.split("\t", 1) for l in L if l and l[0] != "#" and "\t" in l)
    if who not in rows: sys.exit(f"no {who} in {cast}: " + ", ".join(rows))
    tag = "# Thing: " if rows[who].startswith("THING ") else "# Person: "; shared = next(l for l in L if l.startswith(tag))[len(tag):]; text = shared.replace("SUBJECT", rows[who].removeprefix("THING "))
    print(f"sheet {who}: $0.01; ${spent(log):.2f} of ${limit:.2f} spent so far\n{text}")
    send("/v1/text_to_image", {"model": "muse_image_2", "promptText": text, "ratio": "1920:1280", "outputFormat": "png", "outputCount": 1}, out, .01, log, limit, buy=buy)


def selftest():
    global req, upload, length
    calls = []; d = tempfile.mkdtemp(); log = d + "/s.tsv"; p = d + "/p.txt"; open(p, "w").write("Follow Video 1."); ok = []
    def blocked(*a, **k): calls.append(a); raise RuntimeError("network")
    req = upload = urllib.request.urlopen = urllib.request.urlretrieve = blocked; length = lambda f: 5.0
    def says(word, f):
        o = io.StringIO()
        try:
            with contextlib.redirect_stdout(o): f()
            r = o.getvalue().strip().splitlines()[-1]
        except SystemExit as e: r = str(e)
        except RuntimeError as e: r = str(e)
        ok.append(word in r); print("ok  " if ok[-1] else "FAIL", word, "|", r[:110])
    t = lambda **k: take(**{**dict(out=d + "/x.mp4", prompt=p, layout="l.mp4", secs=5, pics=[], log=log, limit=1.0, size="720", buy=True), **k})
    says("nothing sent", lambda: t(buy=False)); says("would pass the limit", lambda: t(limit=.99)); note(log, "a", "a.mp4", .5, "x"); says("would pass the limit", t)
    says("exists", lambda: t(out=p)); says("same", lambda: t(secs=6)); says("no such picture", lambda: t(pics=["a.png"])); says("Image", lambda: t(pics=[p])); quiet = len(calls) == 0; says("network", lambda: t(limit=1.5))
    good = all(ok) and quiet and len(calls) == 1; print("SELFTEST", "OK" if good else "FAILED", f"({len(calls)} blocked call, only after every guard passed)"); sys.exit(not good)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "-h" in a or "--help" in a: print(__doc__); sys.exit()
    if "--selftest" in a: selftest()
    buy = "--buy" in a; a = [x for x in a if x != "--buy"]; o = {"--size": "720"}
    for k in ("--log", "--limit", "--size"):
        if k in a: i = a.index(k); o[k] = a[i + 1]; del a[i:i + 2]
    if "--log" not in o or "--limit" not in o or len(a) < 4 or o["--size"] not in RATE: sys.exit(__doc__)
    if a[0] == "take" and len(a) >= 5: take(a[1], a[2], a[3], int(a[4]), a[5:], o["--log"], float(o["--limit"]), o["--size"], buy)
    elif a[0] == "sheet": sheet(a[1], a[2], a[3], o["--log"], float(o["--limit"]), buy)
    else: sys.exit(__doc__)
