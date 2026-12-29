"""edit_32k.tokens: ~32k tokens of source, then "rewrite this file in full with small changes" (copy-heavy output).
Usage: mkedit.py DIR_OF_strata_tokenizer.py MODEL_GGUF"""
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from strata_tokenizer import Tokenizer
here = Path(__file__).resolve().parent
t = Tokenizer.from_gguf(sys.argv[2])
enc = lambda s: t.encode(s, parse_special=True)
target = (here.parent / "run_flags.py").read_text()
filler = "".join(f"=== {p.name} ===\n{p.read_text()}\n" for p in sorted(here.parent.glob("run_[mpw]*.py")))
filler += (here.parent.parent.parent / "reports/learnings-and-next-steps-2026-12-23.md").read_text()
head = enc("<|im_start|>user\nBelow are project files.\n\n")
tail = enc("\n\n=== run_flags.py ===\n" + target + "\n\nRewrite run_flags.py in full: rename the function wlog to window_log everywhere and "
           "add a one-line docstring to every function that has none. Output only the complete file, starting from its first line."
           "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n```python\n")
body = enc(filler)
n = 32 * 1024 - len(head) - len(tail)
body = (body * (n // len(body) + 1))[:n]
(here / "edit_32k.tokens").write_text(",".join(map(str, head + body + tail)))
print(len(head) + len(body) + len(tail), "tokens")
