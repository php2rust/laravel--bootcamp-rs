"""Load test of `GET /`, one container at a time.

usage: load.py ROUNDS SECONDS CONNECTIONS DATABASE OUTPUT.json VARIANT...

Each container gets CPUs 0 and 1 and 512 MB. The load tool (oha) gets CPUs 2 and 3.
Each round starts a new container with a new copy of the database. The rounds go
through the variants in turn, so a slow period of the computer affects all of them.
"""
import base64, json, os, pathlib, shutil, sqlite3, statistics, subprocess, sys, tempfile, threading, time, urllib.request

ROUNDS, SECONDS, CONNECTIONS = map(int, sys.argv[1:4])
DATABASE, OUTPUT, NAMES = sys.argv[4], sys.argv[5], sys.argv[6:]
NET, IP = "chirper-bench", "172.30.0.10"
KEY = "base64:" + base64.b64encode(os.urandom(32)).decode()
# name: image, port, database folder in the container, user id
VARIANTS = {
    "php": ("chirper:php", 80, "/var/www/html/database", 33),
    "php-sqlite-wal": ("chirper:php-wal", 80, "/var/www/html/database", 33),
    # This port, one change at a time: before the change, with mimalloc, with rusqlite, and as it is now.
    "axum-sqlx-memory": ("chirper:ax-sqlx", 8080, "/data", 65532),
    "axum-rusqlite-memory": ("chirper:ax-driver", 8080, "/data", 65532),
    "axum-rusqlite-database": ("chirper:ax-dbsess", 8080, "/data", 65532),
    "axum-sqlx-mimalloc": ("chirper:ax-sqlxmi", 8080, "/data", 65532),
    "laravel-rust": ("chirper:rust", 8080, "/app/database", 65532),
}


def sh(*a, check=True):
    return subprocess.run(a, check=check, capture_output=True, text=True).stdout.strip()


def memory(cid):
    """Working set in MB, the figure that `docker stats` shows: usage minus inactive file cache."""
    base = pathlib.Path("/sys/fs/cgroup/memory/docker") / cid
    if base.exists():
        used = int((base / "memory.usage_in_bytes").read_text())
        stat, field = (base / "memory.stat").read_text(), "total_inactive_file"
    else:
        base = next(pathlib.Path("/sys/fs/cgroup").rglob(f"*{cid}*"))
        used, stat, field = int((base / "memory.current").read_text()), (base / "memory.stat").read_text(), "inactive_file"
    cache = next(int(l.split()[1]) for l in stat.splitlines() if l.split()[0] == field)
    return (used - cache) / 1e6


def oha(url, seconds):
    out = sh("taskset", "-c", "2,3", "oha", "--no-tui", "--output-format", "json", "--disable-compression",
             "-c", str(CONNECTIONS), "-z", f"{seconds}s", "-w", url)
    return json.loads(out)


def measure(name):
    image, port, folder, uid = VARIANTS[name]
    data = tempfile.mkdtemp(prefix="bench-")
    shutil.copy(DATABASE, f"{data}/database.sqlite")
    for p in (data, f"{data}/database.sqlite"):
        os.chown(p, uid, uid)
    url = f"http://{IP}:{port}/"
    cid = sh("docker", "run", "-d", "--network", NET, "--ip", IP, "--cpuset-cpus", "0,1", "--memory", "512m",
             "-e", f"APP_KEY={KEY}", "-e", f"APP_URL=http://{IP}:{port}", "-v", f"{data}:{folder}", image)
    try:
        start = time.time()
        while True:
            try:
                page = urllib.request.urlopen(url, timeout=5).read().decode()
                break
            except OSError:
                if time.time() - start > 20:
                    raise SystemExit(name + " did not start:\n" + sh("docker", "logs", cid))
                time.sleep(0.05)
        assert page.count("Chirp ") >= 50 and "Chirp 1." in page, page[:500]
        idle = memory(cid)
        oha(url, 4)  # warm up, not counted
        peak, stop = [memory(cid)], threading.Event()
        def watch():
            while not stop.wait(0.25):
                peak.append(memory(cid))
        thread = threading.Thread(target=watch); thread.start()
        r = oha(url, SECONDS)
        stop.set(); thread.join()
        codes, total = r["statusCodeDistribution"], sum(r["statusCodeDistribution"].values())
        db = sqlite3.connect(f"{data}/database.sqlite")
        return {"variant": name, "per_second": round(total / r["summary"]["total"], 1), "pages": total,
                "codes": codes, "errors": r["errorDistribution"],
                "p50_ms": round(r["latencyPercentiles"]["p50"] * 1e3, 1), "p99_ms": round(r["latencyPercentiles"]["p99"] * 1e3, 1),
                "idle_mb": round(idle), "peak_mb": round(max(peak)), "bytes": len(page.encode()),
                "session_rows": db.execute("select count(*) from sessions").fetchone()[0],
                "log_errors": sh("docker", "logs", cid).count("ERROR")}
    finally:
        sh("docker", "rm", "-f", cid)
        shutil.rmtree(data)


sh("docker", "network", "create", "--subnet", "172.30.0.0/24", NET, check=False)
runs = []
for n in range(ROUNDS):
    for name in NAMES:
        runs.append({"round": n + 1, **measure(name)})
        print(json.dumps(runs[-1]), flush=True)
pathlib.Path(OUTPUT).write_text(json.dumps(runs, indent=1) + "\n")
for name in NAMES:
    mine = [r for r in runs if r["variant"] == name]
    rate = [r["per_second"] for r in mine]
    print(f"{name:24} {statistics.median(rate):9.1f}/s ({min(rate)} to {max(rate)})  p50 {statistics.median(r['p50_ms'] for r in mine)} ms"
          f"  p99 {statistics.median(r['p99_ms'] for r in mine)} ms  peak {max(r['peak_mb'] for r in mine)} MB")
