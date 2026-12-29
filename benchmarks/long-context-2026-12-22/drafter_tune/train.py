#!/usr/bin/env python3
"""train.py DUMPS GEN.jsonl OUT_DIR [--eval-only] [--minutes M] [--lr X]: tune the DFlash2 drafter on this model's own replies.

DUMPS: req_*.tbin of STRATA_R9700_TEACHER_DUMP (prompt+reply read as one prompt: ids, bf16 block-input taps of the last 2047 rows).
The network is terminal/tools/dflash2/dflash2_ref.py in batch form, with the causal block mask the engine uses for Qwen4. A block starts at an
anchor (a known token at position s), sees the taps of the positions before s, and predicts s+1..s+7. Loss: cross entropy of the head over the
draft word list, plus the selector's choice among the 16 candidates (true predecessor); later positions weigh less, since they count only when
all before them are right. The two codebooks stay as published. Score: words accepted a round when the drafter's path meets the real text."""
import argparse, json, math, random, struct, sys, time
from pathlib import Path
import numpy as np, torch, torch.nn.functional as F
from safetensors.torch import load_file, save_file
ap = argparse.ArgumentParser(); ap.add_argument("dumps"); ap.add_argument("gen"); ap.add_argument("out"); ap.add_argument("--eval-only", action="store_true")
ap.add_argument("--minutes", type=float, default=60); ap.add_argument("--lr", type=float, default=3e-5); ap.add_argument("--anchors", type=int, default=96); ap.add_argument("--init", default="")
A = ap.parse_args(); D = "cuda"; torch.manual_seed(1); random.seed(1)
M = Path("/mnt/storage/models/dflash2-qwen4-35b-a3b"); DATA = Path("/home/tonym/Projects/strata/docker/strata-qwen4/data")
B, L, H, NH, KV, HD, WIN, MASK, TOPK, GS, KS = 8, 5, 2048, 16, 2, 128, 2048, 248077, 16, 16, 2

def gguf_tensor(path, name):
    f = open(path, "rb"); r = lambda s: struct.unpack("<" + s, f.read(struct.calcsize("<" + s)))
    assert f.read(4) == b"GGUF"; _, nt, nk = r("IQQ"); al = 32; Z = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
    st = lambda: f.read(r("Q")[0])
    for _ in range(nk):
        k = st(); t = r("I")[0]
        if t == 8: st()
        elif t == 9:
            e, n = r("IQ")
            if e == 8: [st() for _ in range(n)]
            else: f.seek(n * Z[e], 1)
        else:
            v = f.read(Z[t])
            if k == b"general.alignment": al = struct.unpack("<I", v)[0]
    hit = None
    for _ in range(nt):
        n = st().decode(); d = r("I")[0]; dims = r("Q" * d); ty, off = r("IQ")
        if n == name: hit = (dims, ty, off)
    base = (f.tell() + al - 1) // al * al; (cols, rows), ty, off = hit
    assert ty in (2, 20), ty
    b = np.memmap(path, np.uint8, "r", base + off, (rows, cols // 32, 18)); d = torch.from_numpy(np.ascontiguousarray(b[..., :2]).view(np.float16)[..., 0].astype(np.float32)).to(D)
    q = torch.from_numpy(np.ascontiguousarray(b[..., 2:])).to(D); n = torch.cat([q & 15, q >> 4], -1).long()
    tab = torch.arange(-8, 8, device=D).float() if ty == 2 else torch.tensor([-127, -104, -83, -65, -49, -35, -22, -10, 1, 13, 25, 38, 53, 69, 89, 113], device=D).float()
    out = torch.empty(rows, cols, dtype=torch.bfloat16, device=D)
    for i in range(0, rows, 16384): out[i:i + 16384] = (tab[n[i:i + 16384]] * d[i:i + 16384, :, None]).view(-1, cols).to(torch.bfloat16)
    return out
dv = torch.from_numpy(np.fromfile(DATA / "draft/draft_vocab_qwen4.bin", np.int32).astype(np.int64)).to(D)
head = gguf_tensor("/mnt/storage/models/heads/qwen4-35b-a3b-head-q4_0.gguf", "output.weight")[dv]
embed = gguf_tensor(str(DATA / "mix/UD-IQ2_M/Qwen4-35B-A3B-UD-IQ2_M-00001-of-00002.gguf"), "token_embd.weight")
inv = torch.full((248320,), -1, dtype=torch.long, device=D); inv[dv] = torch.arange(len(dv), device=D); torch.cuda.empty_cache()
w0 = load_file(A.init or str(M / "model.safetensors")); W = {k: (v.to(D) if "codebook" in k else torch.nn.Parameter(v.float().to(D))) for k, v in w0.items()}
P = [v for v in W.values() if isinstance(v, torch.nn.Parameter)]; invf = 1.0 / (1e7 ** (torch.arange(0, HD, 2, device=D).float() / HD))

def rms(x, w): return x * torch.rsqrt(x.float().pow(2).mean(-1, keepdim=True) + 1e-6).to(x.dtype) * w.to(x.dtype)
def rot(x, p):
    f = p.float()[..., None] * invf; f = torch.cat([f, f], -1); c, s = f.cos().to(x.dtype), f.sin().to(x.dtype); h = HD // 2
    return x * c + torch.cat([-x[..., h:], x[..., :h]], -1) * s
lin = lambda x, n: F.linear(x, W[n + ".weight"].to(x.dtype))
def conv(x, dyn, base):   # x [M,B,H], dyn [M,B,KS,G]
    m, b, _ = x.shape; X = x.view(m, b, H // GS, GS); o = 0
    for i in range(KS):
        v = X if i == 0 else F.pad(X[:, :-i], (0, 0, 0, 0, i, 0)); o = o + (base[i].to(x.dtype).view(H // GS, GS) + dyn[:, :, i, :, None]) * v
    return o.reshape(m, b, H)
def net(taps, pos0, ids, anc):
    """taps [n,5H] of positions pos0.., ids the whole text, anc [M] anchor positions -> hidden rows [M,B-1,H]"""
    n, m = taps.shape[0], len(anc); ctx = rms(lin(taps, "fc"), W["hidden_norm.weight"]); cp = torch.arange(pos0, pos0 + n, device=D)
    tok = torch.full((m, B), MASK, device=D); tok[:, 0] = ids[anc]; h = embed[tok].to(taps.dtype); bp = anc[:, None] + torch.arange(B, device=D)
    see = (cp[None, None] < anc[:, None, None]) & (bp[:, :, None] - cp[None, None] < WIN); blk = torch.ones(B, B, dtype=torch.bool, device=D).tril().expand(m, B, B)
    for l in range(L):
        p = f"layers.{l}."; a = p + "self_attn."
        x = rms(h, W[p + "input_layernorm.weight"]); k = lin(x, p + "attention_conv.kernel_projection").view(m, B, 2, KS, H // GS); x = conv(x, k[:, :, 0], W[p + "attention_conv.base_kernel"][0])
        q = rot(rms(lin(x, a + "q_proj").view(m, B, NH, HD), W[a + "q_norm.weight"]), bp[:, :, None])
        kb = rot(rms(lin(x, a + "k_proj").view(m, B, KV, HD), W[a + "k_norm.weight"]), bp[:, :, None]); vb = lin(x, a + "v_proj").view(m, B, KV, HD)
        kc = rot(rms(lin(ctx, a + "k_proj").view(n, KV, HD), W[a + "k_norm.weight"]), cp[:, None]); vc = lin(ctx, a + "v_proj").view(n, KV, HD)
        # the context's keys and values are shared by all anchors: score them apart from the block's own, one softmax over both
        g = NH // KV; Q = q.view(m * B, KV, g, HD); R = HD ** -0.5
        sc = torch.einsum("bvgd,nvd->bvgn", Q, kc).float() * R; sb = torch.einsum("mbvgd,mcvd->mbvgc", q.view(m, B, KV, g, HD), kb).float() * R
        sc = sc.view(m, B, KV, g, n).masked_fill(~see[:, :, None, None], float("-inf")); sb = sb.masked_fill(~blk[:, :, None, None], float("-inf"))
        w = torch.softmax(torch.cat([sc, sb], -1), -1).to(vc.dtype)
        o = torch.einsum("bvgn,nvd->bvgd", w[..., :n].reshape(m * B, KV, g, n), vc).view(m, B, KV, g, HD) + torch.einsum("mbvgc,mcvd->mbvgd", w[..., n:], vb); o = o.reshape(m, B, NH * HD)
        h = h + conv(lin(o, a + "o_proj"), k[:, :, 1], W[p + "attention_conv.base_kernel"][1])
        x = rms(h, W[p + "post_attention_layernorm.weight"]); k = lin(x, p + "mlp_conv.kernel_projection").view(m, B, 2, KS, H // GS); x = conv(x, k[:, :, 0], W[p + "mlp_conv.base_kernel"][0])
        x = lin(F.silu(lin(x, p + "mlp.gate_proj")) * lin(x, p + "mlp.up_proj"), p + "mlp.down_proj"); h = h + conv(x, k[:, :, 1], W[p + "mlp_conv.base_kernel"][1])
    return rms(h, W["norm.weight"])[:, 1:]
CA, CB = W["candidate_selector.predecessor_codebook"], W["candidate_selector.successor_codebook"]
def cands(o):
    u, j = torch.topk(o @ head.T.to(o.dtype), TOPK, -1); return u, j, lin(o, "candidate_selector.hidden_projection")

class Taps:   # the rows stay on disk (page cache) until a step needs them
    def __init__(self, f, off, rec, idx): self.a = (f, off, rec, idx)
    def to(self, d, **k):
        f, off, rec, idx = self.a; m = np.memmap(f, np.uint8, "r", off, (len(idx), rec)); x = np.ascontiguousarray(m[idx][:, 8:]).view(np.int16)
        return torch.from_numpy(x).view(torch.bfloat16).to(d)
def load(f):
    with open(f, "rb") as h:
        b = h.read(24); assert b[:4] == b"R9TD"; _, n, nt, ne, _ = struct.unpack("<5i", b[4:24]); ids = np.frombuffer(h.read(4 * n), np.int32).copy()
    off, rec = 24 + 4 * n, 8 + 2 * nt * ne; body = f.stat().st_size - off; r = body // rec; hd = np.zeros((r, 2), np.int32)
    m = np.memmap(f, np.uint8, "r", off, (r, rec)); hd[:] = np.ascontiguousarray(m[:, :8]).view(np.int32)
    if body % rec or not (hd[:, 0] == 1).all():   # a decode record (another layout) closes the file: keep the prompt rows before it
        r = int(np.argmax(hd[:, 0] != 1)) if (hd[:, 0] != 1).any() else r; hd = hd[:r]
    o = np.argsort(hd[:, 1], kind="stable"); p = hd[o, 1]; assert len(p) and (np.diff(p) == 1).all() and p[-1] < n, (str(f), p[:3], p[-3:], n)
    return torch.from_numpy(ids).long(), int(p[0]), Taps(f, off, rec, o)
meta = [json.loads(l) for l in (Path(A.dumps) / "order.jsonl").read_text().splitlines()]   # {"file","kind","start"}: start = first token of the reply
S = []
for e in meta:
    ids, p0, t = load(Path(A.dumps) / e["file"]); lo = max(p0 + 1, e["start"]); 
    if len(ids) - lo > 40: S.append((e["kind"], ids, p0, t, lo))
random.Random(7).shuffle(S); nv = max(24, len(S) // 14); VAL, TR = S[:nv], S[nv:]; print(len(TR), "train", len(VAL), "val sequences;", sum(len(s[1]) - s[4] for s in TR), "reply tokens", flush=True)

@torch.no_grad()
def score():
    R = {}; act = [0, 0.0, 0.0]
    for kind, ids, p0, t, lo in VAL:
        g = ids.to(D); anc = torch.arange(lo, len(ids) - B, 3, device=D)[:220]
        if not len(anc): continue
        with torch.autocast(D, torch.bfloat16): o = net(t.to(D), p0, g, anc); u, j, hp = cands(o)
        pred = g[anc]; ok = torch.ones(len(anc), dtype=torch.bool, device=D); chain = torch.ones(len(anc), device=D); acc = torch.zeros(len(anc), device=D); T = torch.ones(len(anc), device=D)
        for i in range(5):   # as live: up to 5 drafts, cut where the product of the selector's probabilities falls below 0.5
            c = dv[j[:, i]]; s = u[:, i].float() + torch.einsum("mkr,mr->mk", CB[c].float(), CA[pred].float() * hp[:, i].float()); pr = torch.softmax(s, -1); q, k = pr.max(-1)
            pred = c.gather(1, k[:, None])[:, 0]; chain = chain * q; use = chain >= 0.5; ok = ok & use & (pred == g[anc + i + 1]); acc += ok; T += use
        r = R.setdefault(kind, [0, 0.0, 0.0]); r[0] += len(anc); r[1] += acc.sum().item(); r[2] += T.sum().item()
    # tokens a round (accepted + 1), rows a round, and an estimated ms a token with the measured ~9 ms + 1.0 ms a row
    res = {k: (1 + a / n, T / n) for k, (n, a, T) in R.items()}; ms = {k: (9 + T) / a for k, (a, T) in res.items()}
    return res, math.exp(sum(math.log(x) for x in ms.values()) / len(ms))
def show(tag):
    r, ms = score(); print(tag, "est ms/token", round(ms, 4), " ".join(f"{k} {a:.2f}/{T:.2f}" for k, (a, T) in sorted(r.items())), flush=True); return ms
best = show("start"); base = best
if A.eval_only: sys.exit()
opt = torch.optim.AdamW(P, lr=A.lr, betas=(0.9, 0.98), weight_decay=0.0, fused=True); Path(A.out).mkdir(exist_ok=True); t0 = time.time(); end = 60 * A.minutes; step = 0; last = 0; wt = 0.8 ** torch.arange(B - 1, device=D).float(); ls = [0.0, 0.0, 0]
def save():
    d = {k: (v.detach().to(torch.bfloat16) if isinstance(v, torch.nn.Parameter) else v).cpu().contiguous() for k, v in W.items()}; save_file(d, Path(A.out) / "model.safetensors")
while time.time() - t0 < end:
    for _ in range(4):   # four texts a step
        kind, ids, p0, t, lo = random.choice(TR); g = ids.to(D, non_blocking=True); c = torch.arange(lo, len(ids) - B, device=D); anc = c[torch.randperm(len(c), device=D)[:A.anchors]]
        if not len(anc): continue
        with torch.autocast(D, torch.bfloat16):
            o = net(t.to(D, non_blocking=True), p0, g, anc); tgt = g[anc[:, None] + torch.arange(1, B, device=D)]; y = inv[tgt]
            lg = (o @ head.T.to(o.dtype)).float(); u, j = torch.topk(lg, TOPK, -1); hp = lin(o, "candidate_selector.hidden_projection").float()
        ce = F.cross_entropy(lg.flatten(0, 1), y.flatten(), ignore_index=-1, reduction="none").view(y.shape)
        pre = torch.cat([g[anc][:, None], tgt[:, :-1]], 1); s = u + torch.einsum("mbkr,mbr->mbk", CB[dv[j]].float(), CA[pre].float() * hp)
        hit = j == y[..., None]; inn = hit.any(-1); sel = F.cross_entropy(s.flatten(0, 1), hit.float().argmax(-1).flatten(), reduction="none").view(y.shape) * inn
        n = y.numel(); a, b = (ce * wt).sum() / n, (sel * wt).sum() / n; ((a + b) / 4).backward(); ls[0] += a.item(); ls[1] += b.item(); ls[2] += 1
    f = (time.time() - t0) / end; lr = A.lr * min(1, (step + 1) / 200) * (0.5 + 0.5 * math.cos(math.pi * min(1, f))) + 1e-7
    for q in opt.param_groups: q["lr"] = lr
    torch.nn.utils.clip_grad_norm_(P, 1.0); opt.step(); opt.zero_grad(set_to_none=True); step += 1
    if time.time() - last > max(60, end / 25):
        ms = show(f"step {step} {time.time() - t0:.0f}s loss {ls[0] / ls[2]:.3f}+{ls[1] / ls[2]:.3f}"); ls = [0.0, 0.0, 0]; last = time.time()
        if ms < best: best = ms; save()
ms = show("end"); 
if ms < best: best = ms; save()
print(f"est ms/token {base:.4f} -> {best:.4f} ({base / best - 1:+.1%} speed)")
