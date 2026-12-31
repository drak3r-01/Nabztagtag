#!/usr/bin/env python3
"""Un Luno émulé et le vrai serveur : tout ce qu'ils se disent, de bout en bout.

  essai.py <programme du serveur> <sim>
"""
import json, os, re, subprocess, sys, tempfile, threading, time, urllib.request

server, sim = map(os.path.abspath, sys.argv[1:3])
MAC, WEB = "02000000c0de", "http://127.0.0.1:18080"
data = tempfile.TemporaryDirectory()
log = open(os.path.join(data.name, "serveur.log"), "w")
srv = subprocess.Popen([server], env={**os.environ, "DATA_DIR": data.name, "HTTP_LISTEN": "127.0.0.1:18080"}, stdout=log, stderr=log)
time.sleep(1)
luno = subprocess.Popen([sim, "127.0.0.1:18080", MAC], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
lines, mark = [], 0
threading.Thread(target=lambda: [lines.append(l.strip()) for l in luno.stdout], daemon=True).start()


def api(path, body=None, method=None, raw=None):
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(WEB + path, data, method=method or ("POST" if data else "GET"))
    with urllib.request.urlopen(r, timeout=20) as f:
        return f.read()


def status():
    return json.loads(api("/api/status"))["rabbits"][0]


def journal():
    return [e["text"] for e in json.loads(api("/api/status"))["events"]]


def do(text):
    luno.stdin.write(text + "\n"), luno.stdin.flush()


def wait(what, seconds=15):
    """Attend une ligne du lapin, ou qu'une fonction dise oui."""
    global mark
    end = time.time() + seconds
    while time.time() < end:
        if callable(what):
            if what():
                return
        else:
            for i in range(mark, len(lines)):
                if re.search(what, lines[i]):
                    mark = i + 1
                    return
        time.sleep(0.05)
    raise SystemExit(f"ÉCHEC : jamais vu {what!r}\n" + "\n".join(lines[-15:]) + "\n" + open(log.name).read()[-2500:])


def step(name):
    global mark
    mark = len(lines)
    print("·", name, flush=True)


R = f"/api/rabbits/{MAC}"
try:
    step("il se connecte et se présente")
    wait("en ligne")
    wait(lambda: status()["online"] and (status().get("state") or {}).get("model") == "luno")
    wait("en ligne, calme, silence, oreilles 0 0")
    step("il parle")
    api(R + "/action", {"type": "say", "value": "Bonjour, je suis Luno."})
    wait("parle, son 22050 Hz"), wait("calme, silence")
    step("un jingle")
    api(R + "/action", {"type": "jingle", "value": "Chimes1"})
    wait("son 22050 Hz"), wait("calme, silence")
    step("les oreilles, depuis le site")
    api(R + "/ears", {"left": 5, "right": 12})
    wait("oreilles en mouvement"), wait("oreilles 5 12")
    step("une oreille tournée à la main")
    do("gauche 9")
    wait(lambda: any("Oreilles bougées à la main : 9 et 12" in t for t in journal()))
    step("une danse")
    api(R + "/action", {"type": "chor", "value": "10,0,led,0,255,0,0,0,motor,1,90,0,0,20,led,4,0,0,255"})
    wait("content"), wait("calme, silence, oreilles 9 12")
    step("la danse au hasard")
    api(R + "/action", {"type": "dance"})
    wait("content"), wait("calme", 30)
    step("un MP3")
    mp3 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "essai.mp3")
    if os.path.exists(mp3):
        api(R + "/audio", raw=open(mp3, "rb").read())
        wait("parle, son 44100 Hz"), wait("calme, silence")
    step("un clic : il donne l'heure ; un autre : il se tait")
    do("clic")
    wait(lambda: "Clic sur la tête" in journal())
    wait("parle, son"), do("clic"), wait("silence")
    time.sleep(1.5)
    step("double clic")
    do("double")
    wait(lambda: "Double clic sur la tête" in journal())
    time.sleep(1.5)
    step("une puce")
    settings = status()["settings"]
    settings["tags"] = {"04a1b2c3": {"name": "Carotte", "action": {"type": "say", "value": "Miam"}}}
    api(R, settings, "PUT")
    do("puce 04a1b2c3")
    wait(lambda: "Puce lue : Carotte" in journal())
    wait("parle"), wait("calme, silence")
    step("un message, lu en mode interactif, en deux pistes")
    api(R + "/messages", {"from": "Ada", "text": "Un."})
    api(R + "/messages", {"from": "Bob", "text": "Deux."})
    time.sleep(6)
    do("clic")
    wait("parle"), wait("réfléchit"), wait("parle"), wait("calme, silence", 20)
    wait(lambda: all(m["read"] for m in status()["settings"]["inbox"]))
    step("la voix : enregistrée, envoyée, répétée")
    do("long")
    wait("écoute")
    wait(lambda: "Voix enregistrée" in journal())
    wait("son 8000 Hz"), wait("calme, silence")
    assert api(R + "/recording")[:4] == b"RIFF"
    step("il dort, il se réveille")
    api(R + "/action", {"type": "sleep"})
    wait("dort, silence, oreilles 10 10, éteint")
    do("double")
    wait("calme, silence, oreilles 9 12", 20)
    step("le serveur redémarre, il revient")
    srv.terminate(), srv.wait()
    wait("hors ligne")
    srv = subprocess.Popen([server], env={**os.environ, "DATA_DIR": data.name, "HTTP_LISTEN": "127.0.0.1:18080"}, stdout=log, stderr=log)
    wait("en ligne", 30)
    print("tout va bien")
finally:
    luno.kill(), srv.kill()
