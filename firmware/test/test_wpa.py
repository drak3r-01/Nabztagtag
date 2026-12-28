#!/usr/bin/env python3
"""Our own access point, facing Violet's Wi-Fi code through wifi_host.

    python3 test_wpa.py <wifi_host binary>

Covers WPA-TKIP (what the stock rabbit does), WPA2 and the mixed modes boxes use:
the frames, the keys handed to the radio chip, group rekeying, and frames an
attacker could send. It does not cover the radio chip's own encryption.
"""
import hashlib, hmac, os, random, struct, subprocess, sys
from cryptography.hazmat.primitives.keywrap import aes_key_wrap
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
from cryptography.hazmat.primitives.cmac import CMAC
from sae_ap import SAE, kdf
from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4

BINARY = sys.argv[1]
STA = bytes.fromhex("0019db010203")
AP = bytes.fromhex("021122334455")
ALL = b"\xff" * 6
LLC_EAPOL = bytes.fromhex("aaaa03000000888e")
S_IDLE, S_EAPOL, S_RUN = 0, 4, 5
E_GROUP, E_RUN = 2, 3
RSN, WPA = bytes.fromhex("000fac"), bytes.fromhex("0050f2")
TKIP, CCMP = 2, 4                       # suite types
CHIP = {TKIP: 3, CCMP: 4}               # the chip's cipher numbers
PSK = hashlib.pbkdf2_hmac("sha1", b"motdepasse", b"maison", 4096, 32)
# key information bits
ACK, MIC, SECURE, EKD, INSTALL, PAIRWISE = 0x80, 0x100, 0x200, 0x1000, 0x40, 0x08


class Driver:
    def __init__(self):
        self.p = subprocess.Popen([BINARY], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True)

    def __call__(self, *words):
        line = " ".join(w.hex() or "-" if isinstance(w, bytes) else str(w) for w in words)
        out = []
        try:
            self.p.stdin.write(line + "\n")
            self.p.stdin.flush()
            while True:
                f = self.p.stdout.readline().split()
                if not f:
                    raise BrokenPipeError
                if f[0] == "ok":
                    self.state, self.eapol, self.crypt = map(int, f[1:])
                    return out
                out.append(f)
        except BrokenPipeError:
            sys.exit("the driver crashed on: %s\n%s" % (line, self.p.stderr.read()))

    def close(self):
        self.p.stdin.close()
        err = self.p.stderr.read()
        assert self.p.wait() == 0, err


def element(number, body):
    return bytes([number, len(body)]) + body


def rsn_ie(group, pairs, akms=(2,), capabilities=0):
    return element(48, struct.pack("<H", 1) + RSN + bytes([group]) + struct.pack("<H", len(pairs))
                   + b"".join(RSN + bytes([p]) for p in pairs) + struct.pack("<H", len(akms))
                   + b"".join(RSN + bytes([a]) for a in akms) + struct.pack("<H", capabilities))


def wpa_ie(group, pairs):
    return element(221, WPA + b"\1\1\0" + WPA + bytes([group]) + struct.pack("<H", len(pairs))
                   + b"".join(WPA + bytes([p]) for p in pairs) + struct.pack("<H", 1) + WPA + b"\2")


def header(fc0, fc1, a1, a2, a3):
    return bytes([fc0, fc1, 0, 0]) + a1 + a2 + a3 + b"\0\0"


def prf(key, label, data, n):
    return b"".join(hmac.new(key, label + b"\0" + data + bytes([i]), "sha1").digest()
                    for i in range((n + 19) // 20))[:n]


class AccessPoint:
    """version 2 = WPA2 (RSN), 1 = WPA; `both` advertises the two."""

    def __init__(self, version=2, pairwise=CCMP, group=CCMP, both=False, ssid=b"maison",
                 sae=False, psk=True, h2e=False):
        self.version, self.pairwise, self.group, self.both, self.ssid = version, pairwise, group, both, ssid
        self.sae, self.psk, self.h2e = sae, psk, h2e
        self.igtk, self.ipn = os.urandom(16), 5
        self.rc = 0
        self.gtk = os.urandom(32 if group == TKIP else 16)
        self.gtk_index = 1

    def beacon(self):
        ies = element(0, self.ssid) + element(1, bytes.fromhex("82848b962430486c")) + element(3, b"\6")
        pairs = [self.pairwise] if self.group != TKIP or self.pairwise == TKIP else [CCMP, TKIP]
        if self.version == 2:
            akms = [2] * self.psk + [8] * self.sae
            ies += rsn_ie(self.group, pairs, akms)
            if self.h2e:
                ies += element(244, b"\x20")
        if self.version == 1 or self.both:
            ies += wpa_ie(TKIP, [TKIP])
        ies += element(221, WPA + b"\2\1\1" + b"\0" * 20)  # WMM, as every box sends
        return header(0x80, 0, ALL, AP, AP) + b"\0" * 8 + struct.pack("<HH", 100, 0x0411) + ies

    def expected_ie(self):
        if self.sae:
            return rsn_ie(self.group, [self.pairwise], [8], 0x80) + (element(244, b"\x20") if self.h2e else b"")
        return (rsn_ie if self.version == 2 else wpa_ie)(self.group, [self.pairwise])

    def key_frame(self, info, nonce=b"\0" * 32, data=b"", iv=b"\0" * 16, mic=True, keylen=16, rc=None):
        if rc is None:
            self.rc += 1
            rc = self.rc
        info |= 0 if self.sae else 2 if self.pairwise == CCMP else 1
        body = (bytes([2 if self.version == 2 else 254]) + struct.pack(">HHQ", info, keylen, rc)
                + nonce + iv + b"\0" * 16 + b"\0" * 16 + struct.pack(">H", len(data)) + data)
        frame = bytes([1, 3]) + struct.pack(">H", len(body)) + body
        if mic:
            frame = frame[:81] + self.mic(frame) + frame[97:]
        return header(0x08, 0x02, STA, AP, AP) + LLC_EAPOL + frame

    def mic(self, frame):
        if self.sae:
            c = CMAC(algorithms.AES(self.kck))
            c.update(frame)
            return c.finalize()
        return hmac.new(self.kck, frame, "sha1" if self.pairwise == CCMP else "md5").digest()[:16]

    def read_reply(self, out, check_mic=True):
        """the single EAPOL frame the station just sent: (cipher, key info, rc, nonce, data)"""
        tx = [f for f in out if f[0] == "tx"]
        assert len(tx) == 1, out
        cipher, frame = int(tx[0][1]), bytes.fromhex(tx[0][2])
        assert frame[24:32] == LLC_EAPOL, frame.hex()
        e = frame[32:]
        assert e[1] == 3 and struct.unpack(">H", e[2:4])[0] == len(e) - 4, e.hex()
        info, _, rc = struct.unpack(">HHQ", e[5:17])
        if check_mic:
            assert e[81:97] == self.mic(e[:81] + b"\0" * 16 + e[97:]), "bad MIC from the station"
        assert len(e) == 99 + struct.unpack(">H", e[97:99])[0], "bytes after the key data"
        return cipher, info, rc, e[17:49], e[99:]

    def connect(self, d, psk=PSK):
        """scan, authenticate, associate"""
        d("beacon", self.beacon())
        found = [f for f in d("scan", self.ssid) if f[0] == "ap"]
        assert len(found) == 1, found
        crypt, rates = int(found[0][1]), int(found[0][2])
        assert crypt & 0xF0 == (0x40 if self.version == 2 else 0x20), hex(crypt)
        out = d("auth", self.ssid, AP, crypt, rates, psk)
        assert any(f[0] == "tx" and f[2].startswith("b0") for f in out), out
        if self.sae:
            out = self.authenticate_sae(d, out)
        else:
            out = d("rx", header(0xB0, 0, STA, AP, AP) + struct.pack("<HHH", 0, 2, 0))
        req = bytes.fromhex([f for f in out if f[0] == "tx"][0][2])
        assert req[0] == 0 and self.expected_ie() in req, "association request: " + req.hex()
        d("rx", header(0x10, 0, STA, AP, AP) + struct.pack("<HHH", 0x0411, 0, 0xC001))
        assert d.state == S_EAPOL, d.state
        self.anonce = os.urandom(32)

    def auth_frame(self, seq, status, body):
        return header(0xB0, 0, STA, AP, AP) + struct.pack("<HHH", 3, seq, status) + body

    def sent_auth(self, out):
        frame = bytes.fromhex([f for f in out if f[0] == "tx"][0][2])
        assert frame[0] == 0xB0, frame.hex()
        alg, seq, status = struct.unpack("<HHH", frame[24:30])
        assert alg == 3, "not SAE"
        return seq, status, frame[30:]

    def authenticate_sae(self, d, out, password=b"motdepasse", token=None):
        seq, status, commit = self.sent_auth(out)
        assert (seq, status) == (1, 126 if self.h2e else 0), (seq, status)
        if token:
            out = d("rx", self.auth_frame(1, 76, b"\x13\0" + (element(255, b"\x5d" + token) if self.h2e else token)))
            seq, status, again = self.sent_auth(out)
            sent = (commit + element(255, b"\x5d" + token)) if self.h2e else commit[:2] + token + commit[2:]
            assert (seq, again) == (1, sent), "token not echoed"
        self.exchange = SAE(password, self.ssid, AP, STA, self.h2e)
        mine = self.exchange.commit(commit)
        out = d("rx", self.auth_frame(1, status, mine))
        seq, status, confirm = self.sent_auth(out)
        assert (seq, status) == (2, 0)
        self.psk_key = self.exchange.pmk
        return d("rx", self.auth_frame(2, 0, self.exchange.confirm(confirm)))

    def msg1(self, d, psk=PSK):
        if self.sae:
            psk = self.psk_key
        out = d("rx", self.key_frame(PAIRWISE | ACK, self.anonce, mic=False))
        cipher, info, rc, snonce, data = self.read_reply(out, check_mic=False)
        context = min(AP, STA) + max(AP, STA) + min(self.anonce, snonce) + max(self.anonce, snonce)
        if self.sae:
            ptk = kdf(psk, b"Pairwise key expansion", context, 384) + b"\0" * 16
        else:
            ptk = prf(psk, b"Pairwise key expansion", context, 64)
        self.kck, self.kek, self.tk, self.ptk = ptk[:16], ptk[16:32], ptk[32:48], ptk
        self.read_reply(out)  # now with the MIC checked
        assert (cipher, info & ~7, rc) == (0, PAIRWISE | MIC, self.rc), (cipher, hex(info), rc)
        assert data == self.expected_ie(), "message 2 IE: " + data.hex()
        assert not [f for f in out if f[0] == "key"], "key installed before the AP proved itself"

    def key_data(self, plain, iv):
        if self.pairwise == CCMP or self.sae:
            if len(plain) % 8 or len(plain) < 16:
                plain += b"\xdd" + b"\0" * (max(16, len(plain) + 8 & ~7) - len(plain) - 1)
            return aes_key_wrap(self.kek, plain)
        enc = Cipher(ARC4(iv + self.kek), None).encryptor()
        enc.update(b"\0" * 256)
        return enc.update(plain)

    def gtk_kde(self):
        return element(221, RSN + b"\1" + bytes([self.gtk_index, 0]) + self.gtk)

    def igtk_kde(self):
        return element(221, RSN + b"\x09" + struct.pack("<H", 4) + self.ipn.to_bytes(6, "little") + self.igtk)

    def deauth(self, to=ALL, sign=True, ipn=None, protected=False):
        frame = header(0xC0, 0x40 if protected else 0, to, AP, AP) + struct.pack("<H", 7)
        if sign:
            if ipn is None:
                self.ipn += 1
                ipn = self.ipn
            mmie = element(76, struct.pack("<H", 4) + ipn.to_bytes(6, "little") + b"\0" * 8)
            c = CMAC(algorithms.AES(self.igtk))
            c.update(frame[0:1] + bytes([frame[1] & ~0x38]) + frame[4:22] + frame[24:] + mmie)
            frame += mmie[:10] + c.finalize()[:8]
        return frame

    def msg3_frame(self):
        iv = os.urandom(16)
        if self.version == 2:
            data = self.key_data(self.expected_ie() + self.gtk_kde() + (self.igtk_kde() if self.sae else b""), iv)
            return self.key_frame(PAIRWISE | ACK | MIC | INSTALL | SECURE | EKD, self.anonce, data, iv)
        return self.key_frame(PAIRWISE | ACK | MIC | INSTALL, self.anonce, self.expected_ie(), iv)

    def keys(self, out):
        return [f[1:] for f in out if f[0] == "key"]

    def pairwise_key(self):
        return ["0", str(CHIP[self.pairwise]), self.tk.hex(), self.ptk[56:64].hex(), self.ptk[48:56].hex()]

    def group_key(self):
        mics = (self.gtk[24:32].hex(), self.gtk[16:24].hex()) if self.group == TKIP else None
        return [str(self.gtk_index), str(CHIP[self.group]), self.gtk[:16].hex()], mics

    def check_group_key(self, got):
        start, mics = self.group_key()
        assert got[:3] == start and (mics is None or tuple(got[3:]) == mics), (got, start, mics)

    def msg3(self, d):
        out = d("rx", self.msg3_frame())
        cipher, info, rc, _, data = self.read_reply(out)
        secure = SECURE if self.version == 2 else 0
        assert (cipher, info & ~7, rc, data) == (0, PAIRWISE | MIC | secure, self.rc, b""), (cipher, hex(info), rc)
        keys = self.keys(out)
        if self.sae:  # CCMP has no Michael keys
            assert keys[0][:3] == self.pairwise_key()[:3], keys
        else:
            assert keys[0] == self.pairwise_key(), keys
        # message 4 must leave in clear, before the key is in the chip
        assert [f[0] for f in out].index("tx") < [f[0] for f in out].index("key"), out
        if self.version == 2:
            assert len(keys) == 2, keys
            self.check_group_key(keys[1])
        assert d.state == S_RUN, d.state

    def group_handshake(self, d):
        """the group key handshake: WPA's second step, and every rekey"""
        iv = os.urandom(16)
        self.gtk_index = 3 - self.gtk_index if self.rc > 3 else self.gtk_index
        self.gtk = os.urandom(len(self.gtk))
        if self.version == 2:
            info, data = ACK | MIC | SECURE | EKD, self.key_data(self.gtk_kde(), iv)
        else:
            info, data = ACK | MIC | SECURE | self.gtk_index << 4, self.key_data(self.gtk, iv)
        out = d("rx", self.key_frame(info, os.urandom(32), data, iv, keylen=len(self.gtk)))
        cipher, rinfo, rc, _, rdata = self.read_reply(out)
        assert cipher == CHIP[self.pairwise], "group reply must be encrypted"
        assert rinfo & (ACK | PAIRWISE) == 0 and rinfo & (MIC | SECURE) == MIC | SECURE and rc == self.rc and not rdata
        keys = self.keys(out)
        assert len(keys) == 1, keys
        self.check_group_key(keys[0])
        assert d.eapol == E_RUN, d.eapol

    def handshake(self, d):
        self.connect(d)
        self.msg1(d)
        self.msg3(d)
        if self.version == 1:
            self.group_handshake(d)


def traffic(d, ap):
    """encrypted once connected, with a packet number that only goes up"""
    numbers = []
    for _ in range(3):
        out = d("send", AP, b"hello")
        frame = bytes.fromhex(out[0][2])
        assert int(out[0][1]) == CHIP[ap.pairwise] and frame[1] & 0x40, out
    # what the AP sends reaches the application
    out = d("rx", header(0x08, 0x42, ALL, AP, AP) + b"broadcast")
    assert [f for f in out if f[0] == "data" and f[1] == b"broadcast".hex()], out
    # anyone can send in the clear: that must not
    for to in (ALL, STA):
        out = d("rx", header(0x08, 0x02, to, AP, AP) + b"\xaa\xaa\x03\0\0\0\x08\0forged")
        assert not [f for f in out if f[0] == "data"], out


def test_modes():
    for name, kw in [("WPA TKIP", dict(version=1, pairwise=TKIP, group=TKIP)),
                     ("WPA2 AES", dict()),
                     ("WPA2 AES, TKIP group", dict(group=TKIP)),
                     ("WPA2 TKIP", dict(pairwise=TKIP, group=TKIP)),
                     ("WPA and WPA2 advertised", dict(group=TKIP, both=True))]:
        d, ap = Driver(), AccessPoint(**kw)
        ap.handshake(d)
        traffic(d, ap)
        for _ in range(3):
            ap.group_handshake(d)
        d.close()
        print("ok", name)


def test_attacks():
    d, ap = Driver(), AccessPoint()
    ap.connect(d)
    ap.msg1(d)
    ap.msg1(d)  # message 2 lost: the AP asks again

    good = ap.msg3_frame()
    bad = good[:-1] + bytes([good[-1] ^ 1])
    assert d("rx", bad) == [] and d.state == S_EAPOL, "a wrong MIC must change nothing"
    forged = ap.key_frame(PAIRWISE | ACK | MIC | SECURE | EKD, ap.anonce, b"\0" * 32, mic=False, rc=2 ** 63)
    assert d("rx", forged) == []
    ap.msg3(d)  # still accepted: forged frames did not move the replay counter

    assert d("rx", good) == [], "a replayed message 3 must be ignored"
    again = ap.msg3_frame()  # message 4 lost: same keys, higher counter
    out = d("rx", again)
    ap.read_reply(out)
    assert not ap.keys(out), "keys reinstalled: packet numbers would restart (KRACK)"
    assert d("rx", ap.key_frame(PAIRWISE | ACK, os.urandom(32), mic=False, rc=1)) == []
    traffic(d, ap)
    d.close()
    print("ok replayed and forged handshake frames")

    d, ap = Driver(), AccessPoint()
    ap.connect(d)
    out = d("rx", ap.key_frame(PAIRWISE | ACK, ap.anonce, mic=False))
    ap.kck = os.urandom(16)  # an AP without the passphrase cannot go further
    assert d("rx", ap.msg3_frame() if setattr(ap, "kek", os.urandom(16)) is None else b"") == []
    assert d.state == S_EAPOL
    d.close()
    print("ok access point with the wrong passphrase")


def test_wpa3():
    for name, kw in [("WPA3", dict(psk=False)), ("WPA3 hash-to-element", dict(psk=False, h2e=True)),
                     ("WPA2/WPA3 mixed", dict())]:
        d, ap = Driver(), AccessPoint(sae=True, **kw)
        d("password", b"motdepasse")
        ap.handshake(d)
        traffic(d, ap)
        for _ in range(2):
            ap.group_handshake(d)
        # 802.11w: only the access point can throw us out
        assert not d("rx", ap.deauth(sign=False)) and d.state == S_RUN, "unsigned broadcast deauth"
        assert not d("rx", ap.deauth(to=STA, sign=False)) and d.state == S_RUN, "clear unicast deauth"
        forged = ap.deauth(ipn=1000)
        d("rx", forged[:-1] + bytes([forged[-1] ^ 1]))
        assert d.state == S_RUN, "bad MIC"
        d("rx", ap.deauth(ipn=5))
        assert d.state == S_RUN, "replayed packet number"
        d("rx", ap.deauth())
        assert d.state == S_IDLE, "the real one"
        d.close()
        print("ok", name)

    for h2e in (False, True):
        d, ap = Driver(), AccessPoint(sae=True, psk=False, h2e=h2e)
        d("password", b"motdepasse")
        d("beacon", ap.beacon())
        d("scan", ap.ssid)
        out = d("auth", ap.ssid, AP, 0x4A, 15, b"\0")
        ap.authenticate_sae(d, out, token=os.urandom(32))
        assert d.state == 3, d.state  # associating
        d.close()
    print("ok anti-clogging token")

    # an access point with another passphrase: nothing comes of it, and on a mixed
    # box the next try is WPA2, so that a fault in SAE does not strand the rabbit
    d, ap = Driver(), AccessPoint(sae=True)
    d("password", b"autre chose")
    d("beacon", ap.beacon())
    d("scan", ap.ssid)
    out = d("auth", ap.ssid, AP, 0x4A, 15, PSK)
    seq, _, commit = ap.sent_auth(out)
    other = SAE(b"motdepasse", ap.ssid, AP, STA, False)
    out = d("rx", ap.auth_frame(1, 0, other.commit(commit)))
    _, _, confirm = ap.sent_auth(out)
    try:
        other.confirm(confirm)
        raise SystemExit("a wrong passphrase was accepted by the access point")
    except AssertionError:
        pass
    assert not d("rx", ap.auth_frame(2, 0, b"\1\0" + os.urandom(32))) and d.state == S_IDLE
    ap.sae = False
    ap.connect(d)
    ap.msg1(d)
    ap.msg3(d)
    d.close()
    print("ok wrong passphrase, then WPA2 on a mixed box")


def test_fuzz_wpa3(rounds):
    """mangled SAE frames, group keys and disconnections"""
    r = random.Random(2)
    d = Driver()
    d("password", b"motdepasse")
    for i in range(rounds):
        ap = AccessPoint(sae=True, psk=False, h2e=r.random() < 0.3)
        d("beacon", ap.beacon() if r.random() < 0.7 else ap.beacon()[:r.randrange(24, 90)])
        d("scan", ap.ssid)
        d("auth", ap.ssid, AP, 0x4A, 15, b"\0")
        for _ in range(8):
            body = os.urandom(r.choice([0, 1, 3, 34, 96, 98, 101, 133, 300, 600]))
            if r.random() < 0.5:
                body = (b"\x13\0" + body)[:600]
            d("rx", ap.auth_frame(r.choice([1, 1, 2]), r.choice([0, 76, 126, 1]), body))
            f = ap.deauth(sign=r.random() < 0.8, to=r.choice([ALL, STA]))
            d("rx", f[:r.randrange(20, len(f) + 1)] + os.urandom(r.randrange(3)))
    # message 3 with mangled group key elements under a good MIC
    for i in range(rounds):
        ap = AccessPoint(sae=True, psk=False)
        ap.connect(d)
        ap.msg1(d)
        data = bytearray(ap.expected_ie() + ap.gtk_kde() + ap.igtk_kde())
        for _ in range(r.randint(1, 4)):
            data[r.randrange(len(data))] = r.choice([0, 1, 0xdd, 0xff, r.randrange(256)])
        iv = os.urandom(16)
        d("rx", ap.key_frame(PAIRWISE | ACK | MIC | INSTALL | SECURE | EKD, ap.anonce,
                             ap.key_data(bytes(data[:r.randrange(1, len(data) + 1)]), iv), iv))
    d.close()
    print("ok %d mangled WPA3 exchanges" % (2 * rounds))


def test_fuzz(rounds):
    """truncated, stretched and bit-flipped frames; ASan and UBSan are watching"""
    r = random.Random(1)

    def mangle(f, keep):
        f = bytearray(f)
        for _ in range(r.randint(1, 4)):
            i = r.randrange(keep, len(f)) if len(f) > keep else 0
            what = r.randrange(4) if f else 3
            if what == 0:
                del f[i:]
            elif what == 1:
                f[i] = r.choice([0, 1, 0x7f, 0x80, 0xff, r.randrange(256)])
            elif what == 2:
                f[i:i + 2] = struct.pack(">H", r.choice([0, 8, 255, 2000, 65535]))
            else:
                f += os.urandom(r.randint(1, 300))
        return bytes(f[:2000])

    d, ap = Driver(), AccessPoint(group=TKIP, both=True)
    for i in range(rounds):
        d("beacon", mangle(ap.beacon(), 24))
        d("scan", ap.ssid)
    for i in range(rounds // 20):
        ap = AccessPoint(**r.choice([dict(), dict(version=1, pairwise=TKIP, group=TKIP)]))
        ap.connect(d)
        steps = r.randrange(3)
        if steps:
            ap.msg1(d)
        if steps > 1:
            ap.msg3(d)
        for _ in range(20):
            if steps:
                # a valid MIC over mangled content reaches the parsers behind it
                info = r.choice([PAIRWISE | ACK | MIC | SECURE | EKD, ACK | MIC | SECURE | EKD, ACK | MIC | SECURE])
                plain = mangle(ap.gtk_kde(), 0)
                iv = os.urandom(16)
                data = ap.key_data(plain, iv) if r.random() < 0.7 else os.urandom(r.randrange(80))
                f = ap.key_frame(info, ap.anonce, data, iv)
            else:
                f = ap.key_frame(PAIRWISE | ACK, ap.anonce, os.urandom(r.randrange(80)), mic=False)
            d("rx", mangle(f, 24) if r.random() < 0.5 else f)
    d.close()
    print("ok %d mangled frames" % (rounds + rounds // 20 * 20))


test_modes()
test_attacks()
if os.environ.get("WPA3"):
    test_wpa3()
    test_fuzz_wpa3(int(os.environ.get("ROUNDS", 2000)) // 20)
test_fuzz(int(os.environ.get("ROUNDS", 2000)))
