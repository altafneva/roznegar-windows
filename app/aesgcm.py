"""AES-256-GCM for the phone sync (128-bit tag appended to the ciphertext, as Java's AES/GCM/NoPadding does).

Uses the `cryptography` package when it is installed; otherwise a small pure-Python version
(same output, fast enough for notes: about 50 KB in well under a second on a Surface).
"""
from __future__ import annotations

try:  # pragma: no cover - depends on what is installed
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM as _FastGCM
except Exception:  # noqa: BLE001
    _FastGCM = None
import os as _os
if _os.environ.get("ROZNEGAR_PURE_GCM"):      # tests: force the built-in version
    _FastGCM = None


class InvalidTag(Exception):
    pass


# ---------------------------------------------------------------- AES block cipher (encrypt only; GCM needs no decrypt)
def _tables():
    sbox = [0] * 256
    p = q = 1
    while True:                       # standard S-box generation
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6)) ^ ((q << 3) | (q >> 5)) ^ ((q << 4) | (q >> 4))
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63

    def xt(a):
        return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1

    t0 = []
    for i in range(256):
        s = sbox[i]
        s2 = xt(s)
        s3 = s2 ^ s
        t0.append((s2 << 24) | (s << 16) | (s << 8) | s3)
    t1 = [((v >> 8) | (v << 24)) & 0xFFFFFFFF for v in t0]
    t2 = [((v >> 16) | (v << 16)) & 0xFFFFFFFF for v in t0]
    t3 = [((v >> 24) | (v << 8)) & 0xFFFFFFFF for v in t0]
    return sbox, t0, t1, t2, t3


_SBOX, _T0, _T1, _T2, _T3 = _tables()


def _expand_key(key: bytes):
    nk = len(key) // 4
    rounds = nk + 6
    w = [int.from_bytes(key[4 * i:4 * i + 4], "big") for i in range(nk)]
    rcon = 1
    s = _SBOX
    for i in range(nk, 4 * (rounds + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
            t = (s[t >> 24] << 24) | (s[(t >> 16) & 255] << 16) | (s[(t >> 8) & 255] << 8) | s[t & 255]
            t ^= rcon << 24
            rcon = ((rcon << 1) ^ 0x1B) & 0xFF if rcon & 0x80 else rcon << 1
        elif nk > 6 and i % nk == 4:
            t = (s[t >> 24] << 24) | (s[(t >> 16) & 255] << 16) | (s[(t >> 8) & 255] << 8) | s[t & 255]
        w.append(w[i - nk] ^ t)
    return w, rounds


def _encrypt_block(w, rounds, block: int) -> int:
    """Encrypt one 128-bit block given as an int; returns an int."""
    T0, T1, T2, T3, S = _T0, _T1, _T2, _T3, _SBOX
    a = (block >> 96) ^ w[0]
    b = ((block >> 64) & 0xFFFFFFFF) ^ w[1]
    c = ((block >> 32) & 0xFFFFFFFF) ^ w[2]
    d = (block & 0xFFFFFFFF) ^ w[3]
    k = 4
    for _ in range(rounds - 1):
        a, b, c, d = (
            T0[a >> 24] ^ T1[(b >> 16) & 255] ^ T2[(c >> 8) & 255] ^ T3[d & 255] ^ w[k],
            T0[b >> 24] ^ T1[(c >> 16) & 255] ^ T2[(d >> 8) & 255] ^ T3[a & 255] ^ w[k + 1],
            T0[c >> 24] ^ T1[(d >> 16) & 255] ^ T2[(a >> 8) & 255] ^ T3[b & 255] ^ w[k + 2],
            T0[d >> 24] ^ T1[(a >> 16) & 255] ^ T2[(b >> 8) & 255] ^ T3[c & 255] ^ w[k + 3],
        )
        k += 4
    a, b, c, d = (
        ((S[a >> 24] << 24) | (S[(b >> 16) & 255] << 16) | (S[(c >> 8) & 255] << 8) | S[d & 255]) ^ w[k],
        ((S[b >> 24] << 24) | (S[(c >> 16) & 255] << 16) | (S[(d >> 8) & 255] << 8) | S[a & 255]) ^ w[k + 1],
        ((S[c >> 24] << 24) | (S[(d >> 16) & 255] << 16) | (S[(a >> 8) & 255] << 8) | S[b & 255]) ^ w[k + 2],
        ((S[d >> 24] << 24) | (S[(a >> 16) & 255] << 16) | (S[(b >> 8) & 255] << 8) | S[c & 255]) ^ w[k + 3],
    )
    return (a << 96) | (b << 64) | (c << 32) | d


# ---------------------------------------------------------------- GHASH with per-byte tables
_R = 0xE1 << 120


def _ghash_tables(h: int):
    basis = []
    v = h
    for _ in range(128):              # basis[i] = H * x^i  (GCM bit order: bit 0 = most significant)
        basis.append(v)
        v = (v >> 1) ^ _R if v & 1 else v >> 1
    tables = []
    for j in range(16):
        t = [0] * 256
        for bit in range(8):
            val = basis[8 * j + bit]
            m = 0x80 >> bit
            for b in range(m, 256, 2 * m):
                for x in range(b, b + m):
                    t[x] ^= val
        tables.append(t)
    return tables


class _PureGCM:
    def __init__(self, key: bytes):
        if len(key) not in (16, 24, 32):
            raise ValueError("AES key must be 16, 24 or 32 bytes")
        self._w, self._rounds = _expand_key(bytes(key))
        self._tab = _ghash_tables(_encrypt_block(self._w, self._rounds, 0))

    def _ghash(self, aad: bytes, ct: bytes) -> int:
        tab = self._tab
        y = 0
        for data in (aad, ct):
            n = len(data)
            for i in range(0, n, 16):
                chunk = data[i:i + 16]
                if len(chunk) < 16:
                    chunk = chunk + bytes(16 - len(chunk))
                x = y ^ int.from_bytes(chunk, "big")
                z = 0
                for j in range(16):
                    z ^= tab[j][(x >> (120 - 8 * j)) & 255]
                y = z
        x = y ^ (((len(aad) * 8) << 64) | (len(ct) * 8))
        z = 0
        for j in range(16):
            z ^= tab[j][(x >> (120 - 8 * j)) & 255]
        return z

    def _ctr(self, j0: int, data: bytes) -> bytes:
        w, r = self._w, self._rounds
        out = bytearray(len(data))
        top = j0 & ~0xFFFFFFFF
        ctr = j0 & 0xFFFFFFFF
        for i in range(0, len(data), 16):
            ctr = (ctr + 1) & 0xFFFFFFFF
            ks = _encrypt_block(w, r, top | ctr).to_bytes(16, "big")
            chunk = data[i:i + 16]
            n = len(chunk)
            out[i:i + n] = (int.from_bytes(chunk, "big") ^ int.from_bytes(ks[:n], "big")).to_bytes(n, "big")
        return bytes(out)

    def _j0(self, nonce: bytes) -> int:
        if len(nonce) != 12:
            raise ValueError("nonce must be 12 bytes")
        return (int.from_bytes(nonce, "big") << 32) | 1

    def encrypt(self, nonce: bytes, data: bytes, aad: bytes | None) -> bytes:
        aad = aad or b""
        j0 = self._j0(nonce)
        ct = self._ctr(j0, data)
        tag = self._ghash(aad, ct) ^ _encrypt_block(self._w, self._rounds, j0)
        return ct + tag.to_bytes(16, "big")

    def decrypt(self, nonce: bytes, data: bytes, aad: bytes | None) -> bytes:
        aad = aad or b""
        if len(data) < 16:
            raise InvalidTag()
        ct, tag = data[:-16], data[-16:]
        j0 = self._j0(nonce)
        want = (self._ghash(aad, ct) ^ _encrypt_block(self._w, self._rounds, j0)).to_bytes(16, "big")
        import hmac
        if not hmac.compare_digest(want, tag):
            raise InvalidTag()
        return self._ctr(j0, ct)


class AESGCM:
    """encrypt(nonce, plaintext, aad) -> ciphertext||tag ; decrypt raises InvalidTag on a wrong key or tampering."""

    def __init__(self, key: bytes, pure: bool = False):
        self._impl = _PureGCM(key) if (pure or _FastGCM is None) else _FastGCM(bytes(key))

    def encrypt(self, nonce: bytes, data: bytes, aad: bytes | None) -> bytes:
        return self._impl.encrypt(nonce, data, aad)

    def decrypt(self, nonce: bytes, data: bytes, aad: bytes | None) -> bytes:
        try:
            return self._impl.decrypt(nonce, data, aad)
        except InvalidTag:
            raise
        except Exception as ex:  # noqa: BLE001 - cryptography's own InvalidTag
            raise InvalidTag() from ex
