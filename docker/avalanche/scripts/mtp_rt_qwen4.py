"""tools/mtp_rt_qwen4.py (qwen4-35b fork) - the MTP draft layer's runtime files (rt/) from a Qwen4 GGUF's in-file
MTP block (Unsloth Qwen4-35B-A3B: blk.40, `nextn_predict_layers` = 1), for the engine's MtpDrafter (--mtp DIR).

tools/mtp_rt.py builds the same folder for Flash-Next from a separate MTP GGUF with Hugging Face names (mtp.*). Here
the block comes in llama.cpp's qwen4exp layout and is mapped back:

    nextn.eh_proj [2H in -> H]          -> fc_embedding = columns [0, H), fc_hidden = columns [H, 2H)
                                           (llama.cpp: eh_proj([enorm(e) ; hnorm(h)_s]); converter: cat(fc_emb, fc_hid))
    nextn.enorm / nextn.hnorm           -> pre_fc_norm_embedding / pre_fc_norm_hidden  (+1 or not: --mtp-norm-plus1)
    nextn.hc_head_{norm,down,up}        -> hyper_connection_mixer.{hc_norm,input_mix_weight_down,input_mix_weight_up}
    hc_{attn,ffn}_down_inject [rows]    -> *_hyper_connection.input_mix_weight_down (first rows) + block_inject_weight (last hc)
    hc_{attn,ffn}_up / _norm            -> *_hyper_connection.input_mix_weight_up / hc_norm
    attn_q/k/v/output, attn_q/k_norm    -> self_attn.q_proj/k_proj/v_proj/o_proj, q_norm/k_norm
    indexer.q_proj + k_proj             -> self_attn.indexer.index_qk_proj (q rows then k rows, as the converter split it)
    indexer.q_norm / k_norm             -> self_attn.indexer.q_layernorm / k_layernorm
    ffn_gate_inp / ffn_gate_inp_shexp   -> mlp.gate / mlp.shared_expert_gate
    ffn_{gate,up,down}_shexp            -> mlp.shared_expert.{gate,up,down}_proj
    ffn_{gate,up,down}_exps             -> experts.bin (native GGUF blocks: [gate rows | up rows | down rows] per expert)

Norms: rt/ holds the multiplier the kernels apply (GemmaRMSNorm's 1 + w).  llama.cpp's converter already added the 1 to
every `*norm.weight` (q/k norms, hc norms, the head mixer's) and to the indexer norms, so those are copied; it did NOT
add it to pre_fc_norm_embedding / pre_fc_norm_hidden (enorm / hnorm), so --enorm-plus1 decides those (A/B by acceptance).

    python tools/mtp_rt_qwen4.py --gguf Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf --out rt [--enorm-plus1]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _paths import gguf_lib  # noqa: E402
gguf = gguf_lib()
from mtp_rt import q8_0  # noqa: E402  (ggml's reference Q8_0 rounding)

Q8 = {"fc_embedding.weight", "fc_hidden.weight", "self_attn.q_proj.weight", "self_attn.k_proj.weight",
      "self_attn.v_proj.weight", "self_attn.o_proj.weight", "self_attn.indexer.index_qk_proj.weight",
      "mlp.shared_expert.gate_proj.weight", "mlp.shared_expert.up_proj.weight", "mlp.shared_expert.down_proj.weight"}


def values(t) -> np.ndarray:
    """A tensor's values as float32, shaped (rows, cols) = (ne1, ne0) for 2-D tensors, flat for 1-D."""
    tt = gguf.GGMLQuantizationType(int(t.tensor_type))
    if tt == gguf.GGMLQuantizationType.F32:
        a = np.asarray(t.data, dtype=np.float32)
    elif tt == gguf.GGMLQuantizationType.BF16:
        a = (np.asarray(t.data).view(np.uint16).astype(np.uint32) << 16).view(np.float32)
    elif tt == gguf.GGMLQuantizationType.F16:
        a = np.asarray(t.data).view(np.float16).astype(np.float32)
    else:
        a = gguf.quants.dequantize(np.asarray(t.data), tt).astype(np.float32)
    shape = [int(x) for x in t.shape]
    return a.reshape(-1) if len(shape) == 1 else a.reshape(shape[1], shape[0])


def bf16(a: np.ndarray) -> bytes:
    return gguf.quants.quantize(np.ascontiguousarray(a, dtype=np.float32), gguf.GGMLQuantizationType.BF16).tobytes()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gguf", required=True, help="the model's shard holding the MTP block (shard 1)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--enorm-plus1", action="store_true", help="add 1 to enorm/hnorm (Gemma style; see the header)")
    ap.add_argument("--experts-q8", action="store_true", help="re-encode the experts as Q8_0 (from their stored type)")
    a = ap.parse_args()
    r = gguf.GGUFReader(a.gguf)
    def meta(key):
        return r.fields[key].contents()
    arch = meta("general.architecture")
    if arch != "qwen4exp":
        print(f"architecture is {arch}, expected qwen4exp"); return 1
    n_blk, n_mtp = int(meta("qwen4exp.block_count")), int(meta("qwen4exp.nextn_predict_layers"))
    if n_mtp != 1:
        print(f"nextn_predict_layers = {n_mtp}; the drafter takes one block"); return 1
    hc = int(meta("qwen4exp.hyper_connection.count"))
    H = int(meta("qwen4exp.embedding_length"))
    b = f"blk.{n_blk - 1}."
    T = {t.name[len(b):]: t for t in r.tensors if t.name.startswith(b)}
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    # ---- experts: native GGUF blocks, [gate rows | up rows | down rows] per expert (NativeExpertLayout)
    g_t, u_t, d_t = T["ffn_gate_exps.weight"], T["ffn_up_exps.weight"], T["ffn_down_exps.weight"]
    if int(g_t.tensor_type) != int(u_t.tensor_type):
        print("gate and up experts differ in type; the layout takes one gate/up type"); return 1
    g, u, d = np.asarray(g_t.data), np.asarray(u_t.data), np.asarray(d_t.data)   # (NE, rows, row_bytes)
    NE, FF = int(g_t.shape[2]), int(g_t.shape[1])
    gu_type, d_type = int(g_t.tensor_type), int(d_t.tensor_type)
    if a.experts_q8:
        def requant(t, arr):
            tt = gguf.GGMLQuantizationType(int(t.tensor_type))
            v = gguf.quants.dequantize(arr, tt).astype(np.float32)              # (NE, rows, cols)
            return np.frombuffer(q8_0(v.reshape(-1, v.shape[-1])), np.uint8).reshape(v.shape[0], v.shape[1], -1)
        g, u, d = requant(g_t, g), requant(u_t, u), requant(d_t, d)
        gu_type = d_type = int(gguf.GGMLQuantizationType.Q8_0)
    with open(out / "experts.bin", "wb") as f:
        for e in range(NE):
            f.write(np.ascontiguousarray(g[e]).tobytes() + np.ascontiguousarray(u[e]).tobytes() + np.ascontiguousarray(d[e]).tobytes())
    blob = (g[0].nbytes + u[0].nbytes + d[0].nbytes)
    (out / "experts.txt").write_text(f"format native\ngu_type {gu_type}\nd_type {d_type}\n"
                                     f"n_expert {NE}\nn_embd {H}\nn_ff {FF}\nblob_bytes {blob}\n", encoding="utf-8")

    # ---- dense tensors, in tools/mtp_rt.py's order and naming
    eh = values(T["nextn.eh_proj.weight"])                                  # (H out, 2H in)
    di_a, di_f = values(T["hc_attn_down_inject.weight"]), values(T["hc_ffn_down_inject.weight"])   # (lr + hc, hc*H)
    plus = 1.0 if a.enorm_plus1 else 0.0
    dense = [
        ("fc_embedding.weight", eh[:, :H]),
        ("fc_hidden.weight", eh[:, H:]),
        ("hyper_connection_mixer.hc_norm.weight", values(T["nextn.hc_head_norm.weight"])),
        ("hyper_connection_mixer.input_mix_weight_down.weight", values(T["nextn.hc_head_down.weight"])),
        ("hyper_connection_mixer.input_mix_weight_up.weight", values(T["nextn.hc_head_up.weight"])),
        ("attn_hyper_connection.block_inject_weight.weight", di_a[-hc:]),
        ("attn_hyper_connection.hc_norm.weight", values(T["hc_attn_norm.weight"])),
        ("attn_hyper_connection.input_mix_weight_down.weight", di_a[:-hc]),
        ("attn_hyper_connection.input_mix_weight_up.weight", values(T["hc_attn_up.weight"])),
        ("mlp.gate.weight", values(T["ffn_gate_inp.weight"])),
        ("mlp.shared_expert.down_proj.weight", values(T["ffn_down_shexp.weight"])),
        ("mlp.shared_expert.gate_proj.weight", values(T["ffn_gate_shexp.weight"])),
        ("mlp.shared_expert.up_proj.weight", values(T["ffn_up_shexp.weight"])),
        ("mlp.shared_expert_gate.weight", values(T["ffn_gate_inp_shexp.weight"]).reshape(1, -1)),
        ("mlp_hyper_connection.block_inject_weight.weight", di_f[-hc:]),
        ("mlp_hyper_connection.hc_norm.weight", values(T["hc_ffn_norm.weight"])),
        ("mlp_hyper_connection.input_mix_weight_down.weight", di_f[:-hc]),
        ("mlp_hyper_connection.input_mix_weight_up.weight", values(T["hc_ffn_up.weight"])),
        ("self_attn.indexer.index_qk_proj.weight",
         np.concatenate([values(T["indexer.q_proj.weight"]), values(T["indexer.k_proj.weight"])], axis=0)),
        ("self_attn.indexer.k_layernorm.weight", values(T["indexer.k_norm.weight"])),
        ("self_attn.indexer.q_layernorm.weight", values(T["indexer.q_norm.weight"])),
        ("self_attn.k_norm.weight", values(T["attn_k_norm.weight"])),
        ("self_attn.k_proj.weight", values(T["attn_k.weight"])),
        ("self_attn.o_proj.weight", values(T["attn_output.weight"])),
        ("self_attn.q_norm.weight", values(T["attn_q_norm.weight"])),
        ("self_attn.q_proj.weight", values(T["attn_q.weight"])),
        ("self_attn.v_proj.weight", values(T["attn_v.weight"])),
        ("pre_fc_norm_embedding.weight", values(T["nextn.enorm.weight"]) + plus),
        ("pre_fc_norm_hidden.weight", values(T["nextn.hnorm.weight"]) + plus),
    ]
    lines, off = [], 0
    with open(out / "dense.bin", "wb") as f:
        for name, arr in dense:
            if not np.isfinite(arr).all():
                print(f"{name}: non-finite values"); return 1
            if arr.ndim == 1:                                       # norms: the multiplier, already 1 + w (see above)
                raw, kind, rows, cols = arr.astype(np.float32).tobytes(), "f32", 1, arr.size
            elif name in Q8:
                raw, kind, (rows, cols) = q8_0(arr.astype(np.float32)), "q8_0", arr.shape
            else:
                raw, kind, (rows, cols) = bf16(arr), "bf16", arr.shape
            pad = (-off) % 256
            f.write(b"\0" * pad); off += pad
            f.write(raw)
            lines.append(f"{name} {kind} {rows} {cols} {off} {len(raw)}")
            off += len(raw)
    (out / "dense.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"experts.bin {NE} x {blob} B [native {gguf.GGMLQuantizationType(int(g_t.tensor_type)).name}/"
          f"{gguf.GGMLQuantizationType(int(d_t.tensor_type)).name}], dense.bin {off} B, {len(lines)} tensors, "
          f"enorm/hnorm {'+1' if a.enorm_plus1 else 'as stored'} -> {out}")
    for l in lines:
        print("  " + l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
