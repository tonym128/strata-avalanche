#!/usr/bin/env python3
"""run_suite.py: the whole benchmark ladder in one unattended go, for the video.

Start it, walk away. It runs every configuration in suite.json (3-bit start, stock 2-bit, each step of the tuning and
kernel work, the live build) on the same fixed prompts and tests, then perplexity of each model file, then builds the
tables. Every finished piece is saved at once to results/<suite>/results.json, so a crash, a reboot or Ctrl-C loses
nothing: run the same command again and it skips what is done. Everything is logged to results/<suite>/suite.log.

  python3 run_suite.py                       the full ladder (several hours; see README.md)
  python3 run_suite.py --dry-run             what would run, what is missing on this PC, nothing changed
  python3 run_suite.py --only 2bit-live,3bit-ours   a subset (same resumable folder)
  python3 run_suite.py --report              rebuild the tables from what is saved
  python3 camera_run.py                      the short on-camera run (separate script)

A configuration that cannot run here (no image, no .env, no switch script) is skipped with the reason in the table;
the run carries on. While the suite runs, every request goes through `dashd proxy`, so dashd records it too.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import contest  # noqa: E402
import strata_bench as sb  # noqa: E402

log = sb.log


def sh(cmd: list[str] | str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, **kw)


def image_exists(tag: str) -> bool:
    return sh(["docker", "image", "inspect", tag]).returncode == 0


def env_file(engine: str) -> Path:
    return sb.DEPLOY / f".env.{engine}"


def read_env(path: Path) -> list[str]:
    return path.read_text().splitlines()


def write_env(base: Path, out: Path, overrides: dict[str, str]) -> None:
    """Copy of an engine's .env with some keys replaced (or added). Keeps mode 600: it holds the API key."""
    lines, seen = [], set()
    for line in read_env(base):
        k = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if k in overrides:
            lines.append(f'{k}="{overrides[k]}"' if " " in overrides[k] else f"{k}={overrides[k]}")
            seen.add(k)
        else:
            lines.append(line)
    lines += [f'{k}="{v}"' if " " in v else f"{k}={v}" for k, v in overrides.items() if k not in seen]
    out.write_text("\n".join(lines) + "\n")
    os.chmod(out, 0o600)


class Ladder:
    """Makes the live container run one rung. A rung is either a named engine (scripts/switch_engine.sh NAME, i.e.
    image strata-avalanche:NAME with .env.NAME), or an image plus another engine's .env with some settings changed:
    for those the suite writes .env.bench-RUNG and tags the image strata-avalanche:bench-RUNG, and removes both after."""

    def __init__(self, args, srv: sb.Server):
        self.args, self.srv, self.made, self.current = args, srv, [], None

    def check(self, r: dict) -> str | None:
        """None when the rung can run here, else the reason it cannot."""
        if not Path(self.args.switch_cmd.split()[0].format(deploy=sb.DEPLOY)).exists():
            return f"no switch script ({self.args.switch_cmd.split()[0]})"
        if r.get("engine"):
            if not image_exists(f"strata-avalanche:{r['engine']}"):
                return f"no image strata-avalanche:{r['engine']}"
            if not env_file(r["engine"]).exists():
                return f"no {env_file(r['engine']).name}"
            return None
        if not image_exists(r["image"]):
            return f"no image {r['image']}" + (" (run build_stock_image.sh, or let the suite build it)" if "stock" in r["image"] else "")
        if not env_file(r["base_engine"]).exists():
            return f"no {env_file(r['base_engine']).name} to start from"
        return None

    def engine_name(self, r: dict) -> str:
        return r["engine"] if r.get("engine") else f"bench-{r['name']}"

    def up(self, r: dict) -> None:
        name = self.engine_name(r)
        if not r.get("engine"):
            write_env(env_file(r["base_engine"]), env_file(name), r.get("env", {}))
            sh(["docker", "tag", r["image"], f"strata-avalanche:{name}"], check=True)
            if name not in self.made:
                self.made.append(name)
        if self.current != name:
            cmd = self.args.switch_cmd.format(engine=name, deploy=sb.DEPLOY)
            log(f"switching engine: {cmd}")
            subprocess.run(cmd, shell=True, check=True)
            self.current = name
        log("waiting for the server (first start of a new setup may pack the model: up to 30 min)")
        self.srv.wait(self.args.load_timeout)
        t0 = time.time()
        self.srv.chat("hi", 4, stream=False)
        r["_load_s"] = round(time.time() - t0, 1)

    def restore(self) -> None:
        if self.args.restore and self.current != self.args.restore:
            log(f"restoring the live engine {self.args.restore}")
            subprocess.run(self.args.switch_cmd.format(engine=self.args.restore, deploy=sb.DEPLOY), shell=True, check=False)
            self.current = self.args.restore
        for name in self.made:
            with contextlib.suppress(OSError):
                env_file(name).unlink()
            sh(["docker", "rmi", f"strata-avalanche:{name}"])   # removes the extra tag only
        self.made = []


def build_stock(args) -> bool:
    """Stock Strata v0.2.42: the live Dockerfile with our kernel patches left out. One build, ~20-40 min."""
    if image_exists(args.stock_image):
        return True
    script = HERE / "build_stock_image.sh"
    log(f"building {args.stock_image} with {script.name} (Strata v0.2.42 without our patches); log in stock_build.log")
    with open(args._outdir / "stock_build.log", "w") as f:
        r = subprocess.run(["bash", str(script), args.stock_image], stdout=f, stderr=subprocess.STDOUT)
    ok = r.returncode == 0 and image_exists(args.stock_image)
    log("stock image built" if ok else "stock image build failed: its rungs are skipped (see stock_build.log)")
    return ok


# ------------------------------------------------------------------------------------------------ tables

def ladder_table(res: dict, suite: dict) -> str:
    rungs = suite["rungs"]
    first = None
    head = ["| # | Setup | Strata version | Our kernel patch | Generation tok/s (engine) | Generation tok/s (client) | vs first | Prompt tok/s @32k | TTFT short (ms) "
            "| VRAM peak (GiB) | Power (W) | HumanEval | GSM8K | Contest 2026 | Contest time (min) | Wikitext-2 PPL | Logged before |",
            "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    rows = []
    for i, r in enumerate(rungs, 1):
        rr = res["results"].get(r["name"], {})
        if rr.get("skipped"):
            rows.append(f"| {i} | {r['label']} | {r.get('strata', '?')} | {r.get('patch', '?')} | skipped: {rr['skipped']} |  |  |  |  |  |  |  |  |  |  |  | {r.get('history', '')} |")
            continue
        m = {k: v for k, _, v, _, _ in sb.metrics(rr)}
        g = m.get("gen_engine") or m.get("gen")
        if g and first is None:
            first = g
        pp = next((v for k, v in m.items() if k.startswith("pp") and k[2:].isdigit() and int(k[2:]) >= 16384), None)
        he = rr.get("humaneval")
        gs = rr.get("gsm8k")
        ct = rr.get("contest")
        p = rr.get("ppl") or res.get("ppl", {}).get(r.get("gguf", ""))
        rows.append("| " + " | ".join([
            str(i), r["label"], r.get("strata", "?"), r.get("patch", "?"), sb.fmt(m.get("gen_engine"), "tok/s"), sb.fmt(m.get("gen"), "tok/s"),
            f"{g / first:.2f}x" if g and first else "-", sb.fmt(pp, "tok/s"), sb.fmt(m.get("ttft"), "ms"),
            sb.fmt(m.get("vram_peak_gib")), sb.fmt(m.get("gen_power_avg_w"), "W"),
            f"{he['passed']}/{he['total']}" if he else "-", f"{gs['correct']}/{gs['total']}" if gs else "-",
            f"{ct['solved']}/{ct['total']}" if ct else "-", f"{ct['minutes']:.0f}" if ct else "-",
            f"{p['ppl']:.3f}" if p else "-", r.get("history", "")]) + " |")
    return "\n".join(head + rows) + "\n"


def write_reports(res: dict, suite: dict, outdir: Path) -> str:
    # per-rung ppl comes from the per-file results
    for r in suite["rungs"]:
        f = r.get("gguf")
        if f and f in res.get("ppl", {}) and not res["results"].get(r["name"], {}).get("skipped"):
            res["results"].setdefault(r["name"], {})["ppl"] = res["ppl"][f]
    md = [f"# {suite['title']}", "", f"Run started {res['meta']['started']} on {res['meta']['gpu']}; {res['meta'].get('minutes', '?')} minutes so far. "
          f"Power profile: {res['meta'].get('power_profile')}.", "", ladder_table(res, suite),
          "Engine = the engine's own timing from its log (what `ab.py` reports); client = measured by this script over HTTP streaming. "
          "\"Logged before\" is what the repo's logs show from 23-26 Dec, measured on other prompts, for reference only.", ""]
    for note in suite.get("footnotes", []):
        md += [note, ""]
    # head-to-head of the two models the video compares
    pair = [n for n in suite.get("compare", []) if res["results"].get(n) and not res["results"][n].get("skipped")]
    if len(pair) >= 2:
        sub = {"meta": res["meta"], "models": [r for r in suite["rungs"] if r["name"] in pair],
               "results": {n: res["results"][n] for n in pair}}
        sub["models"].sort(key=lambda r: pair.index(r["name"]))
        md.append(sb.report(sub, outdir).replace("# Strata benchmark:", "## Head to head:"))
    if res.get("dashd"):
        md += ["## What dashd recorded", "", sb.dashd_table(res["dashd"])]
    text = "\n".join(md)
    (outdir / "ladder.md").write_text(text)
    import csv
    with open(outdir / "ladder.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rung", "label", "strata", "patch", "metric", "description", "value", "unit", "detail"])
        for r in suite["rungs"]:
            rr = res["results"].get(r["name"], {})
            if rr.get("skipped"):
                w.writerow([r["name"], r["label"], r.get("strata", "?"), r.get("patch", "?"), "skipped", rr["skipped"], "", "", ""])
            for k, lab, v, u, d in sb.metrics(rr):
                w.writerow([r["name"], r["label"], r.get("strata", "?"), r.get("patch", "?"), k, lab, v, u, d])
    return text


# ------------------------------------------------------------------------------------------------ run

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--suite", default=str(HERE / "suite.json"))
    ap.add_argument("--results", default=str(HERE / "results"), help="parent folder; the suite saves to results/<suite name>/")
    ap.add_argument("--fresh", action="store_true", help="start a new results folder instead of resuming")
    ap.add_argument("--report", action="store_true", help="only rebuild the tables")
    ap.add_argument("--no-build", action="store_true", help="do not build the stock image if it is missing")
    ap.add_argument("--stock-image", default="strata-avalanche:stock")
    ap.add_argument("--load-timeout", type=float, default=1800)
    ap.add_argument("--no-dashd", action="store_true", help="do not route requests through dashd proxy")
    sb.add_run_args(ap)          # the same knobs as strata_bench.py run (reps, sizes, tests, paths)
    args = ap.parse_args()
    suite = json.loads(Path(args.suite).read_text())
    rungs = [r for r in suite["rungs"] if not args.only or r["name"] in args.only.split(",")]
    if args.quick:
        args.reps, args.humaneval_n, args.gsm8k_n, args.ppl_chunks = min(args.reps, 2), args.humaneval_n or 40, min(args.gsm8k_n, 60), args.ppl_chunks or 60
    for r in suite["rungs"]:
        if r.get("image") == "strata-avalanche:stock":
            r["image"] = args.stock_image
    outdir = Path(args.results) / (suite["name"] + (time.strftime("-%Y%m%d-%H%M") if args.fresh else ""))
    outdir.mkdir(parents=True, exist_ok=True)
    args._outdir = outdir
    sb.LOGFILE = outdir / "suite.log"
    state = outdir / "results.json"
    res = json.loads(state.read_text()) if state.exists() else None
    if args.report:
        if not res:
            raise SystemExit(f"nothing saved in {outdir}")
        print(write_reports(res, suite, outdir))
        return 0

    key = None if args.no_key else (os.environ.get("STRATA_API_KEY") or sb.api_key(Path(args.env_file)))
    srv = sb.Server(args.url, key, thinking=args.thinking)
    gpu, elog = sb.GPU(), sb.EngineLog(Path(args.engine_log) if args.engine_log else None)
    lad = Ladder(args, srv)
    args.stages = [s.strip() for s in args.stages.split(",") if s.strip()]
    warn = sb.preflight(args, gpu, srv)
    need_stock = any(r.get("image") == args.stock_image for r in rungs)

    # the plan: pass 1 runs each rung's stages in order, pass 2 repeats speed in reverse order (A..Z, Z..A)
    jobs = [(r, s, 1) for r in rungs for s in r.get("stages", ["speed"]) if s in args.stages]
    if args.abba:
        jobs += [(r, "speed", 2) for r in reversed(rungs) if "speed" in r.get("stages", ["speed"]) and "speed" in args.stages]
    files = []
    for r in rungs:
        if r.get("ppl") and r.get("gguf") and r["gguf"] not in [f["gguf"] for f in files]:
            files.append(r)
    print(f"Suite {suite['name']}: {len(rungs)} setups, {len(jobs)} server jobs, perplexity for {len(files)} model files. Results: {outdir}")
    for r in rungs:
        why = lad.check(r)
        if why and need_stock and r.get("image") == args.stock_image and not args.no_build and "no image" in why:
            why = None if args.dry_run else why   # it will be built first
            print(f"  {r['name']:18} {'will build the stock image first' if args.dry_run else why or 'ok'}")
        else:
            print(f"  {r['name']:18} {'ok' if not why else 'SKIP: ' + why}   stages: {', '.join(s for s in r.get('stages', ['speed']) if s in args.stages)}")
    for w in warn:
        print("WARNING:", w)
    if args.dry_run:
        done = set(map(tuple, (res or {}).get("done", [])))
        print(f"Already done in {outdir}: {len(done)} of {len(jobs) + len(files)} pieces")
        return 0

    if not res:
        import platform
        res = {"meta": {"version": sb.VERSION, "suite": suite["name"], "started": time.strftime("%Y-%m-%d %H:%M:%S %Z"),
                        "host": f"{platform.node()} {platform.release()}",
                        "gpu": gpu.name(), "vram_total_gib": (gpu.vram_total() or 0) / 2**30, "warnings": warn,
                        "args": {k: v for k, v in vars(args).items() if not k.startswith("_")}},
               "models": [{k: v for k, v in r.items() if not k.startswith("_")} for r in suite["rungs"]],
               "results": {}, "done": [], "ppl": {}}
    res["meta"]["power_profile"] = getattr(args, "_power", "unknown")
    done = {tuple(x) for x in res["done"]}
    t_start = time.time()
    res["meta"].setdefault("first_start_ts", t_start)
    args._wikitext = None
    with contextlib.suppress(Exception):
        args._wikitext = str(sb.wikitext(args.wikitext))
    proxy = None
    if not args.no_dashd:
        proxy = sb.dashd_proxy_start(args.url, args.dashd or "127.0.0.1:8754", args.dashd_exe)
        if proxy or not args.dashd == "":
            srv.via = "http://" + (args.dashd or "127.0.0.1:8754") if proxy else None

    def mark(*piece):
        res["done"].append(list(piece))
        done.add(tuple(piece))
        sb.save(res, outdir)

    old = signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        if need_stock and not args.no_build and any(lad.check(r) for r in rungs if r.get("image") == args.stock_image):
            build_stock(args)
        skip: dict[str, str] = {}
        for r in rungs:
            why = lad.check(r)
            rr = res["results"].setdefault(r["name"], {})
            if why:
                skip[r["name"]] = why
                rr["skipped"] = why
                log(f"skip {r['name']}: {why}")
            else:
                rr.pop("skipped", None)
        sb.save(res, outdir)
        # failed jobs get one more try at the end, so a passing fault does not leave a hole in an unattended run
        for r, stage, p in jobs + jobs:
            if r["name"] in skip or (r["name"], stage, p) in done:
                continue
            rr = res["results"][r["name"]]
            log(f"=== {r['name']} ({r['label']}): {stage}" + (" (second pass)" if p == 2 else ""))
            srv.model = f"qwen4-35b-a3b@{r['name']}"
            srv.tags = {"X-Dashd-Project": "strata-bench", "X-Dashd-Session": f"{suite['name']}-{r['name']}", "X-Dashd-Agent": "strata-bench"}
            try:
                lad.up(r)
                rr["load_s"] = r.get("_load_s")
            except KeyboardInterrupt:
                raise
            except Exception as e:
                rr.setdefault("errors", []).append(f"start: {e}")
                log(f"{r['name']} would not start: {e}; skipping its jobs")
                skip[r["name"]] = f"would not start ({e})"
                rr["skipped"] = skip[r["name"]]
                sb.save(res, outdir)
                continue
            t0 = time.time()
            try:
                if stage == "speed":
                    rr.setdefault("speed", []).append(sb.speed(srv, gpu, elog, args))
                elif stage == "humaneval":
                    rr["humaneval"] = sb.humaneval(srv, args, outdir, r["name"])
                elif stage == "gsm8k":
                    rr["gsm8k"] = sb.gsm8k(srv, args, outdir, r["name"])
                elif stage == "contest":
                    rr["contest"] = contest.run(srv, args, outdir, r["name"], log)
                elif stage == "samples":
                    rr["samples"] = sb.samples(srv, args, outdir, r["name"])
                rr.setdefault("stage_s", {})[f"{stage}{p}"] = round(time.time() - t0)
                mark(r["name"], stage, p)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                rr.setdefault("errors", []).append(f"{stage}: {e}")
                log(f"{stage} failed for {r['name']}: {e} (tried once more at the end, then on the next run)")
                sb.save(res, outdir)
            try:
                write_reports(res, suite, outdir)
            except Exception as e:          # a table bug must never stop an unattended run
                log(f"could not write the tables yet: {e}")
        todo = [f for f in files if (f["gguf"], "ppl", 1) not in done and "ppl" in args.stages]
        if todo:
            log(f"=== perplexity: stopping {args.container} so llama.cpp has the card")
            lad.restore()           # leave a normal engine selected, then stop it
            subprocess.run(["docker", "stop", args.container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                for f in todo:
                    log(f"--- ppl {f['gguf']}")
                    try:
                        res["ppl"][f["gguf"]] = sb.ppl(f, args, outdir)
                        mark(f["gguf"], "ppl", 1)
                    except KeyboardInterrupt:
                        raise
                    except Exception as e:
                        res.setdefault("ppl_errors", {})[f["gguf"]] = str(e)
                        log(f"ppl failed for {f['gguf']}: {e}")
                        sb.save(res, outdir)
            finally:
                subprocess.run(["docker", "start", args.container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except KeyboardInterrupt:
        log("stopped by hand: everything finished so far is saved; run the same command to carry on")
    finally:
        signal.signal(signal.SIGTERM, old)
        with contextlib.suppress(Exception):
            lad.restore()
        if proxy:
            proxy.terminate()
        res["meta"]["minutes"] = round(res["meta"].get("minutes_before", 0) + (time.time() - t_start) / 60, 1)
        res["meta"]["minutes_before"] = res["meta"]["minutes"]
        with contextlib.suppress(Exception):
            res["dashd"] = sb.dashd_pull("strata-bench", res["meta"]["first_start_ts"])
        sb.save(res, outdir)
        text = write_reports(res, suite, outdir)
        print("\n" + text)
        log(f"tables: {outdir / 'ladder.md'} and ladder.csv; everything: results.json")
    return 0


if __name__ == "__main__":
    with sb.performance_profile(not {"--dry-run", "--report", "--keep-power-profile", "-h", "--help"} & set(sys.argv)):
        sys.exit(main())
