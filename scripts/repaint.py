#!/usr/bin/env python3
"""Have HappyWan on Runway paint real-looking people and things over a layout. A real run costs money.

    repaint.py take OUT.mp4 PROMPT.txt LAYOUT.mp4 SECONDS [PICTURE.png ...] --log SPEND.tsv --limit USD [--size 720|1080|480] [--buy]
    repaint.py sheet NAME OUT.png CAST.txt --log SPEND.tsv --limit USD [--buy]      a reference sheet of a made-up person or a thing, $0.01
    repaint.py fetch TASK OUT --log SPEND.tsv                                       waits for a job you already sent, downloads it; sends no job, costs nothing
    repaint.py --selftest                                                           proves the refusals and the fetch, sends nothing

Without --buy it checks your input, prints the price and sends nothing. With --buy it sends the job and you pay for it.
It refuses a run that would take the log past --limit (your budget for the whole project), or an OUT that exists already.
Once it prints "task ...", the job is paid, whatever happens to this script. If it stops, don't send the job again: it prints the fetch command
that picks it up, and refuses a second job for the same OUT while the log has it open. A line with ?OUT and "sending" in the log is a job that may or may not have been taken.
Price, read 26 Dec 2026: 720p 10 credits a second out and 10 in, 1080p 20 and 20, 480p 5 and 5; 1 credit = $0.01. Check it before you buy:
https://docs.dev.runwayml.com/guides/pricing/    SECONDS: 2 to 45, whole, as long as the layout.
Prompts call the layout "Video 1" and the pictures "Image 1", "Image 2" in the order given. No seed: the same input gives another clip.
Writes OUT, OUT.json (the request, without the key) and a line in the log. The key comes from the environment: RUNWAYML_API_SECRET.
Needs Python 3.9 or newer and ffprobe (part of ffmpeg). No other packages.
"""
import contextlib, http.client, io, json, mimetypes, os, shlex, signal, socket, ssl, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, uuid
BASE, VERSION = "https://api.dev.runwayml.com", "2024-11-06"
RATE = {"480": ("auto_480p", 5), "720": ("1280:720", 10), "1080": ("1920:1080", 20)}


class Lost(Exception): """No usable answer: the connection dropped, or the server is busy or down."""
class Offline(Lost): """There never was a connection, so nothing was sent."""


DROPS = (Lost, OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError)


def why(e): return "stopped" if isinstance(e, KeyboardInterrupt) else str(e) if isinstance(e, (Lost, SystemExit)) else f"{type(e).__name__}: {e}"


def key():
    return (os.environ.get("RUNWAYML_API_SECRET") or sys.exit("RUNWAYML_API_SECRET is not set")).strip()


def req(method, path, body=None):
    r = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), method=method, headers={"Authorization": "Bearer " + key(), "X-Runway-Version": VERSION, "Content-Type": "application/json"})
    try:
        try:
            with urllib.request.urlopen(r, timeout=120) as f: b = f.read(); return json.loads(b) if b else {}
        except urllib.error.HTTPError as e:
            text = f"HTTP {e.code} on {method} {path}: {e.read().decode(errors='replace')[:800]}"
            if e.code >= 500 or (e.code == 429 and method == "GET"): raise Lost(text)
            sys.exit(text)                          # a refusal; for a job too: 429 is a full quota
    except DROPS as e:
        if isinstance(e, Lost): raise
        raise (Offline if isinstance(getattr(e, "reason", 0), (socket.gaierror, ConnectionRefusedError, ssl.SSLCertVerificationError)) else Lost)(f"no answer to {method} {path}: {type(e).__name__} {e}")


def upload(path):
    u = req("POST", "/v1/uploads", {"filename": os.path.basename(path), "type": "ephemeral"}); b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (u.get("fields") or {}).items()]
    parts += [f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{os.path.basename(path)}"\r\nContent-Type: {mimetypes.guess_type(path)[0] or "video/mp4"}\r\n\r\n'.encode() + open(path, "rb").read() + b"\r\n", f"--{b}--\r\n".encode()]
    with urllib.request.urlopen(urllib.request.Request(u["uploadUrl"], data=b"".join(parts), method="POST", headers={"Content-Type": f"multipart/form-data; boundary={b}"}), timeout=600): pass
    return u["runwayUri"]


def length(path): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout)


def jobs(log):                                      # task -> (usd, OUT's name, note); the last line of a task counts: first the estimate, then the real cost
    rows = {}
    for line in open(log) if os.path.exists(log) else []:
        p = line.rstrip("\n").split("\t")
        if len(p) >= 4 and p[0] != "time" and line[0] != "#":
            rows[p[2]] = float(p[3]), p[1], "".join(p[4:5])
            if rows[p[2]][2].startswith("started as "): rows.pop("?" + rows[p[2]][2][len("started as "):], None)      # now it has an id
    return rows


def spent(log): return sum(r[0] for r in jobs(log).values())


def note(log, task, out, usd, text):
    os.makedirs(os.path.dirname(os.path.abspath(log)), exist_ok=True); new = not os.path.exists(log) or not os.path.getsize(log)
    cut = not new and not open(log, "rb").read().endswith(b"\n")                         # edited by hand: some editors leave no final newline
    with open(log, "a") as f: f.write("\n" * cut + "time\tout\ttask\tusd\tnote\n" * new + f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{os.path.basename(out)}\t{task}\t{usd:.4f}\t{text}\n")


def beside(log): return os.path.dirname(os.path.realpath(log))
def rel(out, log): return os.path.relpath(os.path.realpath(out), beside(log))      # from the log's folder, so the project can move
def again(task, out, log): return "    " + " ".join(shlex.quote(x) for x in ("python3", sys.argv[0], "fetch", task, out, "--log", log))


def unsure(out, log):
    return f"""Runway may have taken the job, and then you have paid for it. Look at the Usage page on https://dev.runway.com/ first.
No job there: delete the last line with ?{rel(out, log)} from {log} and run this again. If you find the job's id, this picks it up and costs nothing:
{again("TASK", out, log)}"""


def guard(out, usd, log, limit):
    if os.path.exists(out): sys.exit(f"{out} exists; a second take needs its own name")
    rows = jobs(log); mine = rel(out, log)
    for task, (_, name, text) in rows.items():
        if text == "started as " + mine: sys.exit(f"nothing sent: the log has a job for {out} that was started and never finished. It is paid. This picks it up and costs nothing:\n{again(task, out, log)}")
        if (task, text) == ("?" + mine, "sending"): sys.exit(f"nothing sent: the last try for {out} broke off while the job was being sent.\n{unsure(out, log)}")
    for task, (_, name, text) in rows.items():      # older logs have only the file's name
        if text == "started" and name == os.path.basename(out): sys.exit(f"nothing sent: the log has an unfinished job {task} called {name}, and doesn't say in which folder. A different clip? Then give this OUT another name.\nThe same clip? Then it is paid. This picks it up and costs nothing:\n{again(task, out, log)}")
    if spent(log) + usd > limit + 1e-9: sys.exit(f"refused: ${spent(log):.2f} spent + ${usd:.2f} would pass the limit of ${limit:.2f}; nothing sent")


def stops():                                        # a closed terminal or a tool's time limit ends like Ctrl-C, with the message
    for s in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(s) == signal.SIG_DFL: signal.signal(s, signal.default_int_handler)


def writable(out, log):
    try:
        for f in (out, log): os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True)
        open(out + ".part", "wb").close(); os.remove(out + ".part"); open(log, "a").close()
    except OSError as e: sys.exit(f"can't write there: {e}; nothing sent")


def save(out, d):
    with open(out + ".json.part", "w") as f: json.dump(d, f, indent=1)
    os.replace(out + ".json.part", out + ".json")


def poll(task):
    t0 = time.time(); lost = False
    while time.time() - t0 < 1800:
        time.sleep(6)
        try: st = req("GET", "/v1/tasks/" + urllib.parse.quote(task, safe=""))
        except Lost as e:
            if not lost: print(f"{e}\nthe job goes on without me; I keep asking", file=sys.stderr, flush=True)
            lost = True; continue
        if st.get("status") in ("SUCCEEDED", "FAILED", "CANCELLED", "CANCELED"): return st
        lost = False
    sys.exit("no result after 30 min")


def collect(task, out, usd, log, shown, sent=None, lost=None):
    """Wait, download, book. Whatever stops it, the user is left with the command that picks the job up again.
    sent: when this run sent it. lost: the log's "sending" line that this task turns out to be."""
    good = False
    try:
        if sent:
            note(log, task, out, usd, "started as " + rel(out, log)); print("task", task, f"${usd:.2f}", flush=True)
            save(out, dict(ai_generated=True, request=shown, status="STARTED", failure=None, usd=usd, task=task))
        st = poll(task); c = (st.get("cost") or {}).get("credits"); usd = usd if c is None else c / 100; good = st["status"] == "SUCCEEDED"
        if c is None and not usd: print("Runway gave no price and the log has none; I book $0.00, so correct the log", file=sys.stderr)
        if good:
            with urllib.request.urlopen(st["output"][0], timeout=120) as f: clip = f.read()
            with open(out + ".part", "wb") as f: f.write(clip)
        save(out, dict(ai_generated=True, request=shown, status=st["status"], failure=st.get("failure"), usd=usd))
        if good: os.replace(out + ".part", out)
    except BaseException as e:                      # Ctrl-C and sys.exit too
        if not sent and str(e).startswith("HTTP 404 on GET /v1/tasks/"): sys.exit(f"{e}\nRunway doesn't know the task {task}. Compare the id with {log}. If it is right, check that this key belongs to the account that sent the job. Otherwise the job was deleted or canceled, and a new take needs another OUT name.")
        if not (good and os.path.exists(out)): sys.exit(f"{why(e)}\nThe job is paid, don't send it again. This picks it up and costs nothing:\n{again(task, out, log)}")
    note(log, task, out, usd, st["status"] + (f" in {time.time() - sent:.0f} s" if sent else ", fetched"))      # last: a job is only closed once its clip is here
    if lost: note(log, lost, out, 0, "was " + task)
    if not good: sys.exit(f"{st['status']}: {st.get('failureCode')} {st.get('failure')}")
    return usd


def send(path, body, out, usd, log, limit, files=(), buy=False):
    """The guards, then the run. files: [(where in body, path)], uploaded only after every guard passed."""
    guard(out, usd, log, limit)
    if not buy: print("nothing sent; add --buy to pay for it"); return
    key(); writable(out, log); stops(); shown = json.loads(json.dumps(body))
    try:
        for put, p in files: put(body, upload(p)); put(shown, os.path.basename(p))
    except (*DROPS, KeyboardInterrupt) as e: sys.exit(f"the upload stopped, no job sent, nothing to pay: {why(e)}")
    guard(out, usd, log, limit); lost = "?" + rel(out, log); t0 = time.time()           # again: another window may have sent it during the upload
    try:
        save(out, dict(ai_generated=True, request=shown, status="SENDING", failure=None, usd=usd)); note(log, lost, out, usd, "sending")
        task = req("POST", path, body)["id"]
    except (Offline, SystemExit) as e: note(log, lost, out, 0, "not taken"); os.remove(out + ".json"); sys.exit(f"{why(e)}\nno job started, nothing to pay")
    except OSError as e: sys.exit(f"can't write there: {e}; nothing sent")              # req() turns its own into Lost
    except (Lost, KeyError, TypeError, KeyboardInterrupt) as e: sys.exit(f"{why(e)}\nIt broke off while sending the job. {unsure(out, log)}")
    usd = collect(task, out, usd, log, shown, t0); print(f"wrote {out}, ${usd:.2f}; ${spent(log):.2f} of ${limit:.2f} spent")


def fetch(task, out, log):
    if os.path.exists(out): sys.exit(f"{out} exists; give the clip another name")
    writable(out, log); stops(); rows = jobs(log); lost = "?" + rel(out, log); shown = None
    if task in rows or rows.get(lost, ("", "", ""))[2] != "sending": lost = None
    usd, _, text = rows.get(lost or task, (0, "", ""))
    for f in (out, os.path.join(beside(log), text[len("started as "):])):                # the request, saved when the job started
        if shown is None and os.path.exists(f + ".json"):
            try: d = json.load(open(f + ".json"))
            except ValueError: continue             # a broken file must not keep a paid clip away
            if isinstance(d, dict) and d.get("task", task) == task: shown = d.get("request")
    usd = collect(task, out, usd, log, shown, lost=lost); print(f"wrote {out}, ${usd:.2f}; ${spent(log):.2f} spent")


def take(out, prompt, layout, secs, pics, log, limit, size, buy):
    if not str(secs).isdecimal() or not 2 <= int(secs) <= 45: sys.exit(f"SECONDS must be 2 to 45 whole seconds, not {secs}; the layout has to be as long")
    secs = int(secs); ratio, rate = RATE[size]; have = length(layout); usd = rate * (secs + have) / 100; text = open(prompt).read().strip()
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
    global length
    d = tempfile.mkdtemp(); log = d + "/s.tsv"; p = d + "/p.txt"; open(p, "w").write("Follow Video 1."); open(d + "/c.txt", "w").write("# Person: a sheet of SUBJECT\nann\tAnn\n")
    calls, answers, ok, now = [], [], [], [time.time()]
    def web(r, timeout=None):                       # stands in for the network: notes the call, gives the next answer
        calls.append(r if isinstance(r, str) else r.get_method() + " " + r.full_url); a = answers.pop(0) if answers else RuntimeError("network")
        if callable(a): a = a()                     # something happens meanwhile
        if isinstance(a, int): a = urllib.error.HTTPError("", a, "", {}, io.BytesIO(b"no"))
        if isinstance(a, BaseException): raise a
        return io.BytesIO(a if isinstance(a, bytes) else json.dumps(a).encode())
    def wait(s): now[0] += s
    urllib.request.urlopen = web; time.sleep = wait; time.time = lambda: now[0]; length = lambda f: 5.0; os.environ["RUNWAYML_API_SECRET"] = "none"
    def that(name, good, more=""): ok.append(bool(good)); print("ok  " if good else "FAIL", name, "|", more)
    def says(word, f, *replies):
        o = io.StringIO(); answers[:] = replies
        try:
            with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o): f()
            r = o.getvalue().strip().splitlines()[-1]
        except (SystemExit, RuntimeError) as e: r = str(e)
        that(word, word in r and not answers, r.replace("\n", " / ")[:150])
    def bought(): return sum(c.endswith(("/v1/text_to_video", "/v1/text_to_image")) for c in calls)
    def x(name): return f"{d}/{name}.mp4"
    def t(**k): take(**{**dict(out=x("x"), prompt=p, layout=p, secs="5", pics=[], log=log, limit=1.0, size="720", buy=True), **k})
    says("nothing sent", lambda: t(buy=False)); says("would pass the limit", lambda: t(limit=.99)); note(log, "a", "a.mp4", .5, "x"); says("would pass the limit", t)
    says("exists", lambda: t(out=p)); says("same", lambda: t(secs="6")); says("no such picture", lambda: t(pics=["a.png"])); says("Image", lambda: t(pics=[p]))
    for secs in ("4.5", "1", "46", "five"): says("whole seconds", lambda: t(secs=secs))
    says("can't write", lambda: t(out=p + "/x.mp4", limit=9)); says("can't write", lambda: t(log=p + "/s.tsv", limit=9)); quiet = not calls; says("network", lambda: t(limit=1.5)); quiet = quiet and len(calls) == 1

    up = {"uploadUrl": "http://up", "runwayUri": "runway://1"}, b""; busy = {"status": "RUNNING"}; done = {"status": "SUCCEEDED", "cost": {"credits": 90}, "output": ["http://clip"]}
    b = lambda name, **k: lambda: t(out=x(name), limit=99, **k); f = lambda task, name: lambda: fetch(task, x(name), log); read = lambda name: open(name).read()
    says("nothing to pay", b("a"), ConnectionResetError()); that("no job after a failed upload", bought() == 0)
    says("wrote", b("a"), *up, {"id": "A"}, ConnectionResetError(), 503, 429, TimeoutError(), busy, done, b"clip"); that("polling outlives a drop, 503, 429 and a timeout", bought() == 1 and read(x("a")) == "clip" and jobs(log)["A"][0] == .9)
    says("fetch B ", b("b"), *up, {"id": "B"}, *[busy] * 300); says("fetch B ", b("b")); says("fetch B ", b("b", buy=False)); that("30 minutes, then no second job", bought() == 2)
    says("wrote", f("B", "b"), 503, done, b"clip"); that("fetch sends no job, books the cost, writes the same OUT.json", bought() == 2 and jobs(log)["B"][0] == .9 and read(x("b") + ".json") == read(x("a") + ".json"))
    says("exists", f("B", "b"))
    for task, end in (("C", [KeyboardInterrupt()]), ("D", [401]), ("E", [done, ConnectionResetError()]), ("F", [done, 403])):
        n = bought(); says(f"fetch {task} ", b(task), *up, {"id": task}, *end); says(f"fetch {task} ", b(task)); says(f"fetch {task} ", f(task, task), *end); that("a single job, no half clip", bought() == n + 1 and not os.path.exists(x(task)))
    kill = lambda s: lambda: os.kill(os.getpid(), s) or time.sleep(0); start = lambda name: "started as " + rel(x(name), log); s = lambda: sheet("ann", d + "/ann.png", d + "/c.txt", log, 99, True)
    for name, end in (("g1", ConnectionResetError()), ("g2", 502), ("g3", b"<html>"), ("g4", b"\xff\xfe\x00"), ("g5", kill(signal.SIGTERM)), ("g6", kill(signal.SIGHUP))):
        n, usd = bought(), spent(log); says("Usage page", b(name), *up, end); says("Usage page", b(name)); that("a job of unknown fate is sent once and counts", bought() == n + 1 and abs(spent(log) - usd - 1) < 1e-9)
    usd = spent(log); says("Runway doesn't know", f("typo", "g1"), 404); says("wrote", f("G1", "g1"), done, b"clip"); that("its id closes it, at the real cost", abs(spent(log) - usd + .1) < 1e-9 and read(x("g1") + ".json") == read(x("a") + ".json"))
    open(log + "2", "w").writelines(l for l in open(log) if "?g2.mp4" not in l); os.replace(log + "2", log); says("add --buy", b("g2", buy=False))
    usd = spent(log); says("HTTP 429", b("r"), *up, 429); says("nothing to pay", s, urllib.error.URLError(socket.gaierror(8, "no such host")))
    that("a refused job and a dead network cost nothing and block nothing", abs(spent(log) - usd) < 1e-9 and not os.path.exists(x("r") + ".json")); says("add --buy", b("r", buy=False))
    says("fetch T ", b("t"), *up, {"id": "T"}, kill(signal.SIGTERM)); says("Runway doesn't know", f("T", "t"), 404); says("fetch U ", b("u"), *up, {"id": "U"}, 404)
    n = bought(); here = lambda *a: lambda: note(*a) or up[1]                              # what a second window does during the upload
    says("fetch W ", b("w"), up[0], here(log, "W", "w.mp4", 1, start("w"))); says("would pass the limit", lambda: t(out=x("w2"), limit=spent(log) + 1), up[0], here(log, "V", "v.mp4", 1, "x"))
    says("exists", b("w3"), up[0], lambda: open(x("w3"), "w").close() or up[1]); that("a second window doesn't buy again", bought() == n)
    cut = d + "/cut.tsv"; open(cut, "w").write("time\tout\ttask\tusd\tnote\n1\tc.png\tL\t0.0100\tSUCCEEDED"); n = bought(); c = lambda: t(out=x("cut"), log=cut, limit=1.5)
    says("Usage page", c, *up, KeyboardInterrupt()); says("Usage page", c); that("a log without a final newline", bought() == n + 1 and abs(spent(cut) - 1.01) < 1e-9 and "SUCCEEDED\n" in read(cut))
    move = os.replace
    def stop(a, to):
        move(a, to)
        if to == x("m"): raise KeyboardInterrupt
    os.replace = stop; says("wrote", b("m"), *up, {"id": "M"}, done, b"clip"); os.replace = move; that("Ctrl-C right after the clip is saved: booked all the same", jobs(log)["M"][0] == .9 and "SUCCEEDED" in jobs(log)["M"][2])
    says("fetch Q ", b("q"), *up, {"id": "Q"}, KeyboardInterrupt()); open(x("q") + ".json", "w").write("[]"); says("wrote", f("Q", "q"), done, b"clip")
    says("FAILED", b("h"), *up, {"id": "H"}, {"status": "FAILED", "cost": {"credits": 0}}); says("add --buy", b("h", buy=False))
    note(log, "O", "old.mp4", 1, "started"); says("fetch O ", b("old")); says("another name", b("door/old")); says("add --buy", b("k/C", buy=False))
    says("fetch S ", s, {"id": "S"}, KeyboardInterrupt()); says("fetch S ", s)
    good = all(ok) and quiet; print("SELFTEST", "OK" if good else "FAILED", f"({len(ok)} checks, no network; nothing goes out before every guard has passed)"); sys.exit(not good)


if __name__ == "__main__":
    a = sys.argv[1:]
    if "-h" in a or "--help" in a: print(__doc__); sys.exit()
    if "--selftest" in a: selftest()
    buy = "--buy" in a; a = [x for x in a if x != "--buy"]; o = {"--size": "720"}
    for k in ("--log", "--limit", "--size"):
        if k in a: i = a.index(k); o[k] = a[i + 1]; del a[i:i + 2]
    if a[:1] == ["fetch"] and len(a) == 3 and "--log" in o: fetch(a[1], a[2], o["--log"]); sys.exit()
    if "--log" not in o or "--limit" not in o or len(a) < 4 or o["--size"] not in RATE: sys.exit(__doc__)
    if a[0] == "take" and len(a) >= 5: take(a[1], a[2], a[3], a[4], a[5:], o["--log"], float(o["--limit"]), o["--size"], buy)
    elif a[0] == "sheet": sheet(a[1], a[2], a[3], o["--log"], float(o["--limit"]), buy)
    else: sys.exit(__doc__)
