#!/usr/bin/env python3
"""Extract output.weight (Q6_K) from a GGUF shard and write a standalone Q4_0 head GGUF for --native-head-gguf."""
from __future__ import annotations

import argparse
import struct
from pathlib import Path
import numpy as np


def read_gguf_layout(path: Path, target: str = "output.weight"):
    with path.open("rb") as f:
        magic = f.read(4)
        assert magic == b"GGUF", f"not a GGUF file: {path}"
        ver, n_t, n_kv = struct.unpack("<IQQ", f.read(20))

        def rs():
            (l,) = struct.unpack("<Q", f.read(8))
            return f.read(l).decode("utf-8", "replace")

        def skip_v(t):
            sz = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
            if t == 8:
                rs()
            elif t == 9:
                at, al = struct.unpack("<IQ", f.read(12))
                for _ in range(al):
                    skip_v(at)
            else:
                f.seek(sz[t], 1)

        kept_kv = []
        for _ in range(n_kv):
            s0 = f.tell()
            k = rs()
            (vt,) = struct.unpack("<I", f.read(4))
            skip_v(vt)
            s1 = f.tell()
            if k.startswith("split."):
                continue
            f.seek(s0)
            kept_kv.append(f.read(s1 - s0))
        n_kv = len(kept_kv)
        kv_bytes = b"".join(kept_kv)

        found = None
        for _ in range(n_t):
            name = rs()
            (nd,) = struct.unpack("<I", f.read(4))
            dims = struct.unpack(f"<{nd}Q", f.read(8 * nd))
            tt, off = struct.unpack("<IQ", f.read(12))
            if name == target:
                found = (dims, tt, off)
        hdr_end = f.tell()
        data_start = (hdr_end + 31) & ~31
        assert found is not None, f"{target} not found in {path}"
    return ver, n_kv, kv_bytes, found, data_start


def dequant_q6_k(raw: np.ndarray, n_blocks: int) -> np.ndarray:
    """Vectorized ggml Q6_K dequantization: 210 bytes -> 256 float32 values per block."""
    b = raw.reshape(n_blocks, 210)
    ql = b[:, 0:128]
    qh = b[:, 128:192]
    sc = b[:, 192:208].view(np.int8).astype(np.float32)
    d = b[:, 208:210].copy().view(np.float16).astype(np.float32)  # (N, 1)

    out = np.empty((n_blocks, 256), dtype=np.float32)
    for n in range(2):
        ql_n = ql[:, n * 64 : (n + 1) * 64]
        qh_n = qh[:, n * 32 : (n + 1) * 32]
        sc_n = sc[:, n * 8 : (n + 1) * 8]
        # Each half has 128 elements: 4 groups of 32
        q1 = ((ql_n[:, 0:32] & 0xF) | (((qh_n >> 0) & 3) << 4)).astype(np.int8) - 32
        q2 = ((ql_n[:, 32:64] & 0xF) | (((qh_n >> 2) & 3) << 4)).astype(np.int8) - 32
        q3 = ((ql_n[:, 0:32] >> 4) | (((qh_n >> 4) & 3) << 4)).astype(np.int8) - 32
        q4 = ((ql_n[:, 32:64] >> 4) | (((qh_n >> 6) & 3) << 4)).astype(np.int8) - 32

        # Scale index: l in 0..31 -> is = l // 16 (0 or 1)
        s0 = np.repeat(sc_n[:, [0, 1]], 16, axis=1)
        s2 = np.repeat(sc_n[:, [2, 3]], 16, axis=1)
        s4 = np.repeat(sc_n[:, [4, 5]], 16, axis=1)
        s6 = np.repeat(sc_n[:, [6, 7]], 16, axis=1)

        base = n * 128
        out[:, base + 0 : base + 32] = d * s0 * q1
        out[:, base + 32 : base + 64] = d * s2 * q2
        out[:, base + 64 : base + 96] = d * s4 * q3
        out[:, base + 96 : base + 128] = d * s6 * q4
    return out


def quant_q4_0(x: np.ndarray) -> bytes:
    """Vectorized ggml quantize_row_q4_0_ref: 32 float32 -> 18 bytes."""
    b = x.reshape(-1, 32)
    idx = np.abs(b).argmax(axis=-1)
    mx = np.take_along_axis(b, idx[:, None], axis=-1)[:, 0]
    d = mx / np.float32(-8.0)
    inv = np.where(d != 0, 1.0 / np.where(d == 0, 1.0, d), 0.0).astype(np.float32)
    q = np.minimum(15, np.maximum(0, (b * inv[:, None] + np.float32(8.5)).astype(np.int32))).astype(np.uint8)
    out = np.empty((b.shape[0], 18), dtype=np.uint8)
    out[:, 0:2] = d.astype(np.float16).view(np.uint8).reshape(-1, 2)
    out[:, 2:18] = q[:, :16] | (q[:, 16:] << 4)
    return out.tobytes()


def quant_q3_k(x: np.ndarray) -> bytes:
    """Vectorized ggml block_q3_K encoder: 256 float32 -> 110 bytes (type 11)."""
    n_blocks = x.shape[0]
    # 16 sub-blocks of 16 elements
    sb = x.reshape(n_blocks, 16, 16)
    idx = np.abs(sb).argmax(axis=-1)
    mx = np.take_along_axis(sb, idx[:, :, None], axis=-1)[:, :, 0]
    # Signed 3-bit range is [-4, 3]; scale = max_signed / -4.0
    sub_scale = mx / np.float32(-4.0)

    # Super-block scale: map max |sub_scale| to -32..31
    s_idx = np.abs(sub_scale).argmax(axis=-1)
    max_scale = np.take_along_axis(sub_scale, s_idx[:, None], axis=-1)[:, 0]
    iscale = np.where(max_scale != 0, np.float32(-32.0) / np.where(max_scale == 0, np.float32(1.0), max_scale), np.float32(0.0))
    d_fp16 = np.where(max_scale != 0, np.float32(1.0) / np.where(iscale == 0, np.float32(1.0), iscale), np.float32(0.0)).astype(np.float16)
    d_f32 = d_fp16.astype(np.float32)

    l_sc = np.rint(iscale[:, None] * sub_scale).astype(np.int32)
    l_sc = np.clip(l_sc, -32, 31) + 32  # 0..63 (6-bit unsigned)

    # Pack 16x 6-bit scales into 12 bytes matching ggml quantize_row_q3_K_ref
    scales = np.zeros((n_blocks, 12), dtype=np.uint8)
    for j in range(16):
        lj = l_sc[:, j].astype(np.uint8)
        if j < 8:
            scales[:, j] |= (lj & 0xF)
        else:
            scales[:, j - 8] |= ((lj & 0xF) << 4)
        scales[:, (j % 4) + 8] |= ((lj >> 4) << (2 * (j // 4)))

    # Recompute exact effective scale per sub-block after quantization
    sc_signed = (l_sc - 32).astype(np.float32)
    eff_d = d_f32[:, None] * sc_signed
    inv_d = np.where(eff_d != 0, np.float32(1.0) / np.where(eff_d == 0, np.float32(1.0), eff_d), np.float32(0.0))
    q_i = np.clip(np.rint(sb * inv_d[:, :, None]), -4, 3).astype(np.int32) + 4  # 0..7
    L = q_i.reshape(n_blocks, 256).astype(np.uint8)

    # High bit -> hmask[32]: bit b for j in [32*b, 32*(b+1))
    hmask = np.zeros((n_blocks, 32), dtype=np.uint8)
    for b in range(8):
        hi = (L[:, b * 32 : (b + 1) * 32] > 3).astype(np.uint8)
        hmask |= (hi << b)
    L_lo = L & 3

    # Low 2 bits -> qs[64]
    qs = np.empty((n_blocks, 64), dtype=np.uint8)
    for half in range(2):
        base = half * 128
        qbase = half * 32
        qs[:, qbase : qbase + 32] = (
            L_lo[:, base : base + 32]
            | (L_lo[:, base + 32 : base + 64] << 2)
            | (L_lo[:, base + 64 : base + 96] << 4)
            | (L_lo[:, base + 96 : base + 128] << 6)
        )

    out = np.empty((n_blocks, 110), dtype=np.uint8)
    out[:, 0:32] = hmask
    out[:, 32:96] = qs
    out[:, 96:108] = scales
    out[:, 108:110] = d_fp16.view(np.uint8).reshape(n_blocks, 2)
    return out.tobytes()


def dequant_q3_k(raw: np.ndarray, n_blocks: int) -> np.ndarray:
    """Reference dequantizer matching ggml block_q3_K to verify bit-exact packing."""
    b = raw.reshape(n_blocks, 110)
    hm = b[:, 0:32]
    qs = b[:, 32:96]
    sc_b = b[:, 96:108]
    d = b[:, 108:110].copy().view(np.float16).astype(np.float32)

    # Unpack 16 signed scales
    sc = np.empty((n_blocks, 16), dtype=np.float32)
    for j in range(16):
        lo = (sc_b[:, j] & 0xF) if j < 8 else (sc_b[:, j - 8] >> 4)
        hi = (sc_b[:, 8 + (j % 4)] >> (2 * (j // 4))) & 3
        sc[:, j] = ((lo | (hi << 4)).astype(np.int32) - 32).astype(np.float32)

    L = np.empty((n_blocks, 256), dtype=np.int32)
    for half in range(2):
        base = half * 128
        qb = qs[:, half * 32 : (half + 1) * 32]
        L[:, base : base + 32] = (qb >> 0) & 3
        L[:, base + 32 : base + 64] = (qb >> 2) & 3
        L[:, base + 64 : base + 96] = (qb >> 4) & 3
        L[:, base + 96 : base + 128] = (qb >> 6) & 3
    for bit in range(8):
        L[:, bit * 32 : (bit + 1) * 32] += ((hm >> bit) & 1).astype(np.int32) * 4
    L -= 4

    out = L.reshape(n_blocks, 16, 16).astype(np.float32) * (d[:, None, :] * sc[:, :, None])
    return out.reshape(n_blocks, 256)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src_gguf", type=Path)
    ap.add_argument("out_gguf", type=Path)
    ap.add_argument("--format", choices=["q4_0", "q3_k"], default="q4_0")
    args = ap.parse_args()

    ggml_type = 2 if args.format == "q4_0" else 11
    ver, n_kv, kv_bytes, (dims, tt, off), data_start = read_gguf_layout(args.src_gguf, "output.weight")
    assert tt == 14, f"expected Q6_K (type 14), got {tt}"
    n_elem = int(dims[0]) * int(dims[1])
    n_blocks = n_elem // 256
    raw_bytes = n_blocks * 210
    print(f"Reading output.weight {dims} Q6_K ({raw_bytes / 1e6:.2f} MB) -> {args.format.upper()} from {args.src_gguf.name}...")
    with args.src_gguf.open("rb") as f:
        f.seek(data_start + off)
        raw = np.frombuffer(f.read(raw_bytes), dtype=np.uint8)

    chunk_blocks = 65536
    chunks = []
    dot_sum = 0.0
    n1_sum = 0.0
    n2_sum = 0.0
    err_sum = 0.0
    for i in range(0, n_blocks, chunk_blocks):
        nb = min(chunk_blocks, n_blocks - i)
        fp = dequant_q6_k(raw[i * 210 : (i + nb) * 210], nb)
        if args.format == "q4_0":
            c = quant_q4_0(fp)
        else:
            c = quant_q3_k(fp)
            if i == 0:
                dq = dequant_q3_k(np.frombuffer(c, dtype=np.uint8), nb)
                diff = (dq - fp).astype(np.float64)
                err_sum += float((diff * diff).sum())
                dot_sum += float((dq.astype(np.float64) * fp.astype(np.float64)).sum())
                n1_sum += float((dq.astype(np.float64) ** 2).sum())
                n2_sum += float((fp.astype(np.float64) ** 2).sum())
        chunks.append(c)
    payload = b"".join(chunks)

    if args.format == "q3_k" and n1_sum > 0 and n2_sum > 0:
        cos = dot_sum / (np.sqrt(n1_sum) * np.sqrt(n2_sum))
        rmse = np.sqrt(err_sum / (min(chunk_blocks, n_blocks) * 256))
        print(f"Roundtrip check (chunk 0): Q3_K vs Q6_K cosine={cos:.6f}, rmse={rmse:.6f}")

    name_b = b"output.weight"
    t_info = struct.pack("<Q", len(name_b)) + name_b + struct.pack("<I", len(dims)) + struct.pack(f"<{len(dims)}Q", *dims) + struct.pack("<IQ", ggml_type, 0)
    hdr = b"GGUF" + struct.pack("<IQQ", ver, 1, n_kv) + kv_bytes + t_info
    pad = (-len(hdr)) % 32
    args.out_gguf.parent.mkdir(parents=True, exist_ok=True)
    with args.out_gguf.open("wb") as o:
        o.write(hdr)
        o.write(b"\x00" * pad)
        o.write(payload)
    print(f"Wrote {args.out_gguf}: {args.format.upper()} output.weight = {len(payload) / 1e6:.2f} MB (-{100 * (1 - len(payload) / raw_bytes):.1f}% vs Q6_K)")


if __name__ == "__main__":
    main()
