"""The access point's half of SAE (802.11-2020 12.4), written apart from the
firmware's: plain affine P-256, slow and short."""
import hashlib, hmac, secrets

p = 2**256 - 2**224 + 2**192 + 2**96 - 1
r = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
b = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b


def add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    if P[0] == Q[0] and (P[1] + Q[1]) % p == 0:
        return None
    s = ((3 * P[0] * P[0] - 3) * pow(2 * P[1], -1, p) if P == Q else (Q[1] - P[1]) * pow(Q[0] - P[0], -1, p)) % p
    x = (s * s - P[0] - Q[0]) % p
    return x, (s * (P[0] - x) - P[1]) % p


def mul(k, P):
    R = None
    while k:
        if k & 1:
            R = add(R, P)
        P, k = add(P, P), k >> 1
    return R


def rhs(x):
    return (x * x * x - 3 * x + b) % p


def sqrt(v):
    y = pow(v, (p + 1) // 4, p)
    return y if y * y % p == v else None


def H(key, data):
    return hmac.new(key, data, hashlib.sha256).digest()


def kdf(key, label, context, bits):
    out = b"".join(H(key, i.to_bytes(2, "little") + label + context + bits.to_bytes(2, "little"))
                   for i in range(1, (bits + 255) // 256 + 1))
    return out[:bits // 8]


def enc(P):
    return P[0].to_bytes(32, "big") + P[1].to_bytes(32, "big")


def pwe_hunt(password, a, b_):
    found = None
    for counter in range(1, 41):
        seed = H(max(a, b_) + min(a, b_), password + bytes([counter]))
        x = int.from_bytes(kdf(seed, b"SAE Hunting and Pecking", p.to_bytes(32, "big"), 256), "big")
        if x < p and found is None and sqrt(rhs(x)) is not None:
            y = sqrt(rhs(x))
            found = x, y if y & 1 == seed[-1] & 1 else p - y
    return found


def sswu(u):
    z = p - 10
    m = (z * z * u**4 + z * u * u) % p
    if m:
        x1 = -b * pow(-3, -1, p) * (1 + pow(m, -1, p)) % p
    else:
        x1 = b * pow(z * -3, -1, p) % p
    x, y = x1, sqrt(rhs(x1))
    if y is None:
        x = z * u * u * x1 % p
        y = sqrt(rhs(x))
    return x, y if y & 1 == u & 1 else p - y


def pwe_h2e(password, ssid, a, b_):
    seed = H(ssid, password)

    def expand(info):
        t1 = H(seed, info + b"\1")
        return (t1 + H(seed, t1 + info + b"\2"))[:48]

    pt = add(*[sswu(int.from_bytes(expand(b"SAE Hash to Element u%d P%d" % (i, i)), "big") % p) for i in (1, 2)])
    val = int.from_bytes(H(b"\0" * 32, max(a, b_) + min(a, b_)), "big") % (r - 1) + 1
    return mul(val, pt)


class SAE:
    def __init__(self, password, ssid, own, peer, h2e):
        self.pwe = pwe_h2e(password, ssid, own, peer) if h2e else pwe_hunt(password, own, peer)

    def commit(self, their):
        """their commit body -> our commit body; derives the keys"""
        assert their[:2] == b"\x13\0", "group"
        self.ts = int.from_bytes(their[2:34], "big")
        self.te = int.from_bytes(their[34:66], "big"), int.from_bytes(their[66:98], "big")
        assert 1 < self.ts < r and self.te[1] ** 2 % p == rhs(self.te[0])
        rand, mask = secrets.randbelow(r - 2) + 2, secrets.randbelow(r - 2) + 2
        self.s = (rand + mask) % r
        e = mul(mask, self.pwe)
        self.e = e[0], p - e[1]
        k = mul(rand, add(mul(self.ts, self.pwe), self.te))[0].to_bytes(32, "big")
        total = ((self.s + self.ts) % r).to_bytes(32, "big")
        keys = kdf(H(b"\0" * 32, k), b"SAE KCK and PMK", total, 512)
        self.kck, self.pmk = keys[:32], keys[32:]
        return b"\x13\0" + self.s.to_bytes(32, "big") + enc(self.e)

    def confirm(self, their):
        """check their confirm, return ours"""
        mine, theirs = self.s.to_bytes(32, "big") + enc(self.e), self.ts.to_bytes(32, "big") + enc(self.te)
        assert their[2:] == H(self.kck, their[:2] + theirs + mine), "the station's confirm"
        return b"\1\0" + H(self.kck, b"\1\0" + mine + theirs)
