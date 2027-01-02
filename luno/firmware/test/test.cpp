// Essais sur PC : make -C luno/firmware/test
#include <cassert>
#include <cmath>
#include <cstring>
#include <fstream>
#include <sstream>

#include "../lib/luno/nfc.h"
#include "pc.h"
using namespace luno;

static void check(bool ok, int line, const char* what) {
  if (!ok) printf("ÉCHEC ligne %d : %s\n", line, what), exit(1);
}
#define CHECK(...) check(bool(__VA_ARGS__), __LINE__, #__VA_ARGS__)

static string slurp(const string& path) {
  std::ifstream f(path, std::ios::binary);
  std::stringstream s;
  s << f.rdbuf();
  CHECK(!s.str().empty());
  return s.str();
}
static Source memory(const string& data, size_t& at) {
  return [&](char* into, int size) {
    int n = std::min<size_t>(size, data.size() - at);
    memcpy(into, data.data() + at, n);
    at += n;
    return n;
  };
}
struct Heard {
  bool ok;
  int rate = 0;
  std::vector<int16_t> samples;
};
static Heard listen(const string& data) {
  Heard h{};
  size_t at = 0;
  h.ok = decode(memory(data, at), [&](const int16_t* s, int n, int rate) {
    h.rate = rate;
    h.samples.insert(h.samples.end(), s, s + n);
    return true;
  });
  return h;
}
static float power(const std::vector<int16_t>& s) {
  double sum = 0;
  for (int v : s) sum += double(v) * v;
  return sqrt(sum / std::max<size_t>(1, s.size()));
}

static void text() {
  for (string s : {"", "a", "ab", "abc", "\xff\x01\x7f"}) CHECK(unbase64(base64(s)) == s);
  CHECK(base64("username") == "dXNlcm5hbWU=");
  CHECK(attribute("<iq type='set' id=\"ka-1\">", "id") == "ka-1");
  CHECK(attribute("<iq xid='no'>", "id").empty() && attribute("<iq id=", "id").empty());
}

static void frames() {
  std::vector<Block> b;
  CHECK(readFrame(string("\x7f\x04\x00\x00\x02hi\x0b\x00\x00\x01\x01\xff", 13), b) && b.size() == 2 && b[0].data == "hi" && b[1].kind == 11);
  // Des trames coupées ou menteuses ne doivent rien casser.
  string good("\x7f\x0a\x00\x00\x03xyz\xff", 9);
  for (size_t i = 0; i < good.size(); i++) b.clear(), CHECK(!readFrame(good.substr(0, i), b));
  b.clear();
  CHECK(!readFrame(string("\x7f\x0a\xff\xff\xff" "a\xff", 7), b));
  for (int i = 0; i < 200000; i++) {
    string junk(pick(60), 0);
    for (char& c : junk) c = dice();
    if (!junk.empty()) junk[0] = 0x7F;
    b.clear(), readFrame(junk, b), readProgram(junk);
  }
}

static void stanzas() {
  string b = "<?xml version='1.0'?><stream:stream to='x'><stream:features><a/></stream:features>  <presence/><message to='a'><packet>QUJD</pac";
  CHECK(nextStanza(b) == "<stream:stream to='x'>");
  CHECK(nextStanza(b) == "<stream:features><a/></stream:features>");
  CHECK(nextStanza(b) == "<presence/>");
  CHECK(nextStanza(b).empty());
  b += "ket></message>";
  CHECK(starts(nextStanza(b), "<message") && b.empty());
}

static void tags() {
  // L'exemple du manuel du PN532 : demander sa version.
  CHECK(nfcCommand("\x02") == string("\x00\x00\xFF\x02\xFE\xD4\x02\x2A\x00", 9));
  string body("\xD5\x4B\x01\x01\x00\x04\x08\x04\x04\xA1\xB2\xC3", 12), raw("\x01\x00\x00\xFF\x0C\xF4", 6), data;
  uint8_t sum = 0;
  for (char c : body) sum += c;
  raw += body + char(-sum) + char(0);
  CHECK(nfcAnswer(raw, 0x4A, data) && nfcTag(data) == "04a1b2c3");
  for (size_t i = 0; i < raw.size() - 1; i++) CHECK(!nfcAnswer(raw.substr(0, i), 0x4A, data));
  CHECK(nfcTag(string("\x00", 1)).empty() && nfcTag(string("\x01\x01\x00\x04\x08\x07\x04", 7)).empty());
}

static void sounds(const string& server) {
  Heard h = listen(melody({{440, 500}}));
  CHECK(h.ok && h.rate == 16000 && h.samples.size() == 8000 && power(h.samples) > 1000);
  // La voix : aller et retour par la compression du serveur.
  std::vector<int16_t> voice(VOICE_RATE * 2);
  for (size_t i = 0; i < voice.size(); i++) voice[i] = 9000 * sin(i * 0.2) + 3000 * sin(i * 0.031);
  Recorder r;
  for (size_t i = 0; i < voice.size(); i += 160) r.add(&voice[i], 160);
  string wav = r.finish();
  CHECK(wav.size() % 256 == 60);
  h = listen(wav);
  CHECK(h.ok && h.rate == VOICE_RATE && h.samples.size() >= voice.size());
  for (size_t i = 0; i < voice.size(); i++) h.samples[i] -= voice[i];
  h.samples.resize(voice.size());
  printf("  voix : bruit de compression %.1f %%\n", 100 * power(h.samples) / power(voice));
  CHECK(power(h.samples) < 0.05 * power(voice));
  std::ofstream("voix.wav", std::ios::binary) << wav;
  // Tous les jingles du serveur.
  int n = 0;
  for (const char* name : {"1noteA4", "3notesA4G5G5", "Chimes1", "Glock1", "Vibra1", "connexion", "interf_communion", "tension"}) {
    h = listen(slurp(server + "/sounds/" + name + ".mid"));
    CHECK(h.ok && h.rate == 22050 && power(h.samples) > 300);
    CHECK(h.samples.size() > 5000 && h.samples.size() < 22050 * 20);
    n++;
  }
  // Un la du MIDI est bien un la.
  h = listen(slurp(server + "/sounds/1noteA4.mid"));
  int crossings = 0;
  for (int i = 1; i < 22050 / 2; i++) crossings += h.samples[i - 1] < 0 && h.samples[i] >= 0;
  printf("  %d jingles lus, 1noteA4 mesurée à %d Hz\n", n, crossings * 2);
  // Du bruit, des fichiers coupés.
  string mid = slurp(server + "/sounds/interf_communion.mid"), pcm = melody({{440, 50}});
  for (int i = 0; i < 3000; i++) {
    string bad = pick(3) == 0 ? mid : pick(2) ? pcm : wav.substr(0, 2000);
    for (int k = 0; k < 4; k++) bad[pick(bad.size())] = dice();
    size_t at = 0;
    long most = 0;
    decode(memory(bad, at), [&](const int16_t*, int k, int) { return (most += k) < 200000; });
  }
}

static void mp3(const char* file) {
  Heard h = listen(slurp(file));
  printf("  MP3 : %d Hz, %.2f s\n", h.rate, float(h.samples.size()) / h.rate);
  CHECK(h.ok && h.rate == 44100 && fabs(h.samples.size() / 44100. - 2) < 0.1 && power(h.samples) > 1000);
}

static void earsMove() {
  FakeEars fake;
  Ears e;
  auto live = [&](int ms) {
    for (uint32_t end = now() + ms; !past(end);) fake.tick(e), e.tick(fake.angle), pause(10);
  };
  live(500);
  for (int p : {5, 10, 0, 16, 1}) {
    e.go(LEFT, p), e.go(RIGHT, p, true);
    live(4000);
    CHECK(!e.moving() && e.position(LEFT) == p && e.position(RIGHT) == p);
  }
  e.go(LEFT, 1 + HOLES);  // un tour complet revient au même endroit
  live(1000);
  CHECK(e.moving());
  live(3500);
  CHECK(!e.moving() && e.position(LEFT) == 1 && !e.touched());
  fake.angle[LEFT] = 0.5f;  // quelqu'un la tourne
  live(500);
  CHECK(!e.touched());
  live(1500);
  CHECK(e.touched() && !e.touched() && e.turned == LEFT && (e.position(LEFT) == 8 || e.position(LEFT) == 9));
  fake.jammed = true;
  e.go(LEFT, 0);
  live(2500);
  CHECK(!e.moving() && e.stuck(LEFT));
  float none[2] = {-1, -1};
  e.tick(none), e.go(LEFT, 5);
  CHECK(!e.moving() && !e.present(LEFT));
}

static void clicks() {
  Touch t;
  auto hold = [&](bool down, int ms) {
    int got = 0;
    for (uint32_t end = now() + ms; !past(end); pause(5))
      if (int p = t.tick(down)) got = got * 10 + p;
    return got;
  };
  CHECK(hold(true, 100) == 0 && hold(false, 600) == Touch::CLICK);
  CHECK(hold(true, 80) == 0 && hold(false, 120) == 0 && hold(true, 80) == 0 && hold(false, 600) == Touch::DOUBLE);
  CHECK(hold(true, 1200) == Touch::LONG && hold(false, 600) == 0);
  CHECK(hold(true, 100) == 0 && hold(false, 600) == Touch::CLICK);
}

static void dances() {
  Ears e;
  Lights l;
  FakeEars fake;
  Dance d(e, l);
  // unité 100 ms ; nez rouge ; 1 s plus tard, socle bleu.
  string s("\0\0\0\0\0\x01\x0a\x00\x07\x04\xff\0\0\0\0\x0a\x07\x00\0\0\xff\0\0\x05\0\0\0\0", 28);
  d.start(s);
  d.tick(true);
  CHECK(l.dance[NOSE] == (Rgb{255, 0, 0}) && l.dance[BASE] == Rgb{});
  pause(1100), d.tick(true);
  CHECK(l.dance[BASE] == (Rgb{0, 0, 255}) && d.running());
  pause(600), d.tick(true);
  CHECK(!d.running());
  for (int i = 0; i < 20000; i++) {
    string junk(9 + pick(60), 0);
    for (char& c : junk) c = pick(2) ? pick(21) : dice();
    d.start(junk);
    for (int k = 0; k < 5; k++) d.tick(true);
    d.stop();
  }
  d.start(stretch());
  uint32_t began = now();
  while (d.running() && now() - began < 120000) fake.tick(e), e.tick(fake.angle), d.tick(true), pause(20);
  printf("  étirement : %.0f s\n", (now() - began) / 1000.);
  CHECK(!d.running() && now() - began > 3000 && e.position(LEFT) == 0);
}

static void lamps() {
  Lights l;
  std::array<Rgb, ZONES> z;
  const int most[] = {0, 5, 6, 6, 0, 0, 3, 10};
  for (int s : {1, 2, 3, 6, 7})
    for (int v = 0; v <= most[s]; v++) {
      l.shown = {{s, v}};
      int lit = 0;
      for (uint32_t t = 0; t < 8000; t += 37) {
        l.ambient(t, z);
        for (int i = 1; i < 4; i++) lit += z[i].r + z[i].g + z[i].b > 60;
      }
      CHECK((lit > 0) == !(s == MAIL && v == 0));
    }
  Strip white;
  white.fill({255, 255, 255});
  limit(white, 100, 400);
  float sum = 0;
  for (Rgb c : white) sum += (c.r + c.g + c.b) * 20 / 255.f + 1;
  printf("  tout blanc : %.0f mA\n", sum);
  CHECK(sum <= 425);
}

static void pictures() {  // yeux.ppm : à regarder
  const int W = 240, MOODS = 8;
  std::ofstream f("yeux.ppm", std::ios::binary);
  f << "P6\n" << W * 2 << " " << W * MOODS << "\n255\n";
  for (int m = 0; m < MOODS; m++) {
    Eyes e;
    e.mood = Mood(m);
    e.look(0, 0, 1000);
    e.voice = 0.8;
    for (int i = 0; i < 100; i++) pause(16), e.tick();
    while (e.open(0) < 0.3 && Mood(m) != Mood::SLEEPY) pause(16), e.tick();
    uint16_t line[W];
    int top, bottom;
    e.span(W / 2, W, top, bottom);
    for (int y = 0; y < W; y++)
      for (int eye = 0; eye < 2; eye++) {
        e.row(eye, y, W, W / 2, W / 2, W, line);
        for (uint16_t c : line) CHECK(!c || (y >= top && y <= bottom)), f << char(c >> 11 << 3) << char((c >> 5 & 63) << 2) << char((c & 31) << 3);
      }
  }
}

int main(int argc, char** argv) {
  setvbuf(stdout, nullptr, _IOLBF, 0);
  CHECK(argc > 1);
  auto run = [](const char* name, std::function<void()> f) { printf("%s\n", name), f(); };
  run("texte", text), run("trames", frames), run("liaison", stanzas), run("puces", tags);
  run("sons", [&] { sounds(argv[1]); });
  if (argc > 2) run("mp3", [&] { mp3(argv[2]); });
  run("lumières", lamps), run("clics", clicks);
  speed = 4;
  run("oreilles", earsMove);
  run("danses", dances), run("yeux", pictures);
  printf("tout va bien\n");
}
