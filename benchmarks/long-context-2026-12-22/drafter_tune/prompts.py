#!/usr/bin/env python3
"""prompts.py OUT.jsonl N: prompts for tuning the drafter. Topic templates, open-source code (Python's library, Strata, MIT) and its documents.
Nothing from the live chat, the exams or drafter_eval's prompts."""
import json, pathlib, random, sys, sysconfig
R = random.Random(20261226); out, N = sys.argv[1], int(sys.argv[2])
SRC = pathlib.Path("/home/tonym/Projects/strata/build-42/src-ours")
lib = pathlib.Path(sysconfig.get_paths()["stdlib"])
PY = sorted(p for p in lib.glob("*.py") if 3000 < p.stat().st_size < 200000) + sorted(p for p in (SRC / "terminal").rglob("*.py") if 3000 < p.stat().st_size < 200000)[:300]
CPP = sorted(p for d in ("engine/src", "engine/include") for p in (SRC / d).rglob("*") if p.suffix in (".cpp", ".hpp") and 3000 < p.stat().st_size < 400000)[:400]
DOC = sorted(p for p in (SRC / "docs").rglob("*.md") if p.stat().st_size > 4000)
def cut(ps, lo, hi):
    L = R.choice(ps).read_text(errors="replace").splitlines(); n = R.randint(lo, hi); i = R.randrange(max(1, len(L) - n)); return "\n".join(L[i:i + n])[:14000]
T = "a rate limiter|a priority queue|a CSV importer|a retry decorator|a config loader|a job scheduler|a markdown parser|a diff viewer|a websocket client|a file watcher|a binary search tree|a graph search|a matrix class|a text tokenizer|an event bus|a log rotator|a password generator|an image thumbnailer|a REST client with paging|a SQL query builder|a state machine|a command line todo app|a ring buffer|a thread pool|a dependency resolver|a calendar parser|a cache with expiry|a template engine|a unit converter|a URL shortener|a bank account model|a chess move checker|an expense tracker|a sudoku solver|a weather report formatter|a tar archiver|an inventory service|a trie|a bloom filter|a game of life".split("|")
LANG = "Python Python Python TypeScript JavaScript Go Rust C++ Java C# Bash SQL PHP Kotlin Swift".split()
SUB = "photosynthesis|the French Revolution|how vaccines work|black holes|compound interest|the Roman aqueducts|coffee brewing|DNS|garbage collection in programming languages|public key cryptography|sourdough bread|plate tectonics|the history of jazz|marathon training|urban beekeeping|how a heat pump works|the Silk Road|inflation|sleep and memory|database indexes|Kubernetes for beginners|negotiating a salary|home network security|learning the piano as an adult|electric car batteries|the offside rule|container gardening|consensus algorithms|options trading risks|the immune system|writing a cover letter|a week in Portugal|choosing a bicycle|raising a puppy|time zones in software|the water cycle|stoicism|how airplanes fly|first aid for burns|solar panels on a flat roof".split("|")
STY = ["Explain {} to a curious teenager.", "Give me a practical guide to {}.", "What are the most common misconceptions about {}?", "Write a balanced overview of {} with headings.", "I know nothing about {}. Where do I start?", "Compare the main approaches to {} in a table and recommend one.", "Write a friendly email to a colleague about {}.", "Answer briefly: what matters most about {} and why?"]
GEN = ["Write a short story in which {} plays a part.", "Write a poem about {}.", "Write a dialogue between two friends who disagree about {}.", "Write a blog post about {} with a personal tone.", "Schreibe einen kurzen Aufsatz ueber {}.", "Ecris un court article sur {}."]
CODE = ["Write {} in {}, with tests.", "Implement {} in {}. Explain the design first.", "Show me {} in {} and its time complexity.", "Write {} in {} as a small command line program with help text.", "Design the API of {} in {} and then implement it."]
ED = ["Add type hints and docstrings to this code. Reply with the full code.\n\n", "Fix any bugs you find in this code and show the corrected version in full.\n\n", "Refactor this code for readability, keep its behaviour, and show all of it.\n\n", "Return a unified diff that adds error handling to this code.\n\n", "Add logging to this code and return the whole file.\n\n", "Convert this code to {} and keep the structure.\n\n"]
RD = ["Review this code and list concrete problems with line references.\n\n", "Explain step by step what this code does.\n\n", "Write unit tests for this code.\n\n", "Which edge cases does this code miss?\n\n"]
DG = ["Summarise this document in about 300 words.\n\n", "List the key facts of this document as bullet points.\n\n", "Write release notes based on this document.\n\n", "Turn this document into a table of settings, meaning and default.\n\n", "What would a new user misunderstand here? Suggest a rewrite.\n\n", "Extract every number in this document with its meaning, as JSON.\n\n"]
JS = ["Generate a JSON array of {n} realistic records about {s}, each with 6 to 9 fields.", "Write a JSON schema for data about {s} and two valid examples.", "Write a docker compose file and an nginx config for an application that manages {s}.", "Write a YAML configuration for a service about {s}, with comments.", "Create an SQL schema about {s} with sample inserts."]
def think():
    a, b, c, d = (R.randint(3, 97) for _ in range(4))
    return R.choice([f"A shop sells pens in packs of {a} and pencils in packs of {b}. What is the smallest number of packs of each so the counts are equal?", f"Find all integers x with x^2 - {a + b}x + {a * b} = 0 and explain.", f"A tank fills in {a} minutes with one pump and in {b} minutes with another. Both run for {c % 7 + 1} minutes, then only the first. When is it full?", f"How many numbers from 1 to {a * 50} are divisible by {b % 9 + 2} but not by {c % 7 + 3}?",
        f"What is the probability that {c % 5 + 2} dice show a sum above {c % 9 + 5}?", f"Five people sit in a row. Two of them refuse to sit together. How many seatings are there? Then generalise to {d % 9 + 6} people.", f"Compute the remainder of {a}^{b} divided by {c + 2}.", f"A loan of {a * 1000} euros at {b % 9 + 1}% a year is paid back in {c % 20 + 5} equal years. What is the yearly payment?",
        f"My Python service leaks about {a} MB an hour under load. Plan how to find the cause.", f"Should a team of {c % 12 + 3} split its monolith into services? Weigh it up for {R.choice(SUB)} software.", "Why does this fail sometimes?\n\n" + cut(PY, 20, 60)])
def one():
    k = R.choices("chat story code edit review digest json think".split(), [13, 8, 17, 16, 10, 12, 8, 16])[0]
    lang = R.choice(LANG); s = R.choice(SUB)
    f = lambda ps, lo, hi: "```\n" + cut(ps, lo, hi) + "\n```"
    if k == "chat": t = R.choice(STY).format(s)
    elif k == "story": t = R.choice(GEN).format(s)
    elif k == "code": t = R.choice(CODE).format(R.choice(T), lang)
    elif k == "edit": t = R.choice(ED).format(lang) + f(PY if R.random() < .7 else CPP, 25, 110)
    elif k == "review": t = R.choice(RD) + f(PY if R.random() < .5 else CPP, 30, 140)
    elif k == "digest": t = R.choice(DG) + cut(DOC, 30, 120)
    elif k == "json": t = R.choice(JS).format(n=R.randint(6, 16), s=s)
    else: t = think()
    return {"kind": k, "think": k == "think" or R.random() < .3, "text": t}
seen = set()
with open(out, "w") as f:
    i = 0
    while i < N:
        p = one()
        if p["text"] in seen: continue
        seen.add(p["text"]); p["id"] = i; f.write(json.dumps(p) + "\n"); i += 1
