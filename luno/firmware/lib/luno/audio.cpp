#include "audio.h"

#include <algorithm>
#include <cmath>
#include <condition_variable>
#include <cstring>
#include <mutex>

#define MINIMP3_IMPLEMENTATION
#define MINIMP3_ONLY_MP3
#define MINIMP3_NO_SIMD
#include "minimp3.h"

namespace luno {

// --- IMA ADPCM : quatre bits par échantillon ---

static const int16_t STEPS[89] = {7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767};
static const int8_t TURNS[8] = {-1, -1, -1, -1, 2, 4, 6, 8};

static void follow(int& value, int& index, int nibble) {
  int step = STEPS[index], diff = step >> 3;
  if (nibble & 1) diff += step >> 2;
  if (nibble & 2) diff += step >> 1;
  if (nibble & 4) diff += step;
  value = std::clamp(value + (nibble & 8 ? -diff : diff), -32768, 32767);
  index = std::clamp(index + TURNS[nibble & 7], 0, 88);
}

const int BLOCK = 256, PER_BLOCK = 505, VOICE = VOICE_RATE;

void Recorder::add(const int16_t* samples, int n) {
  waiting.insert(waiting.end(), samples, samples + n);
  while (waiting.size() >= PER_BLOCK) block();
}

void Recorder::block() {
  int value = waiting[0];
  data += {char(value), char(value >> 8), char(index), 0};
  int pair = 0;
  for (int i = 1; i < PER_BLOCK; i++) {
    int step = STEPS[index], diff = waiting[i] - value, nibble = 0;
    if (diff < 0) nibble = 8, diff = -diff;
    for (int bit = 4; bit; bit >>= 1, step >>= 1)
      if (diff >= step) nibble |= bit, diff -= step;
    follow(value, index, nibble);
    if (i & 1) pair = nibble;
    else data += char(pair | nibble << 4);
  }
  waiting.erase(waiting.begin(), waiting.begin() + PER_BLOCK);
}

static void put(string& s, uint32_t v, int bytes) {
  for (; bytes--; v >>= 8) s += char(v);
}

string Recorder::finish() {
  if (!waiting.empty()) {
    waiting.resize(PER_BLOCK, 0);
    block();
  }
  string s = "RIFF";
  put(s, data.size() + 52, 4);
  s += "WAVEfmt ";
  put(s, 20, 4);
  put(s, 0x11, 2), put(s, 1, 2), put(s, VOICE, 4), put(s, VOICE * BLOCK / PER_BLOCK, 4);
  put(s, BLOCK, 2), put(s, 4, 2), put(s, 2, 2), put(s, PER_BLOCK, 2);
  s += "fact";
  put(s, 4, 4), put(s, data.size() / BLOCK * PER_BLOCK, 4);
  s += "data";
  put(s, data.size(), 4);
  s += data;
  data.clear();
  index = 0;
  return s;
}

// --- lire un son ---

namespace {

// Des octets lus d'avance, pour regarder avant de prendre.
struct Reader {
  const Source& source;
  std::vector<uint8_t> buffer;
  size_t at = 0;
  bool dry = false;
  explicit Reader(const Source& s) : source(s) {}

  size_t have() const { return buffer.size() - at; }
  const uint8_t* data() const { return buffer.data() + at; }
  void skip(size_t n) { at += std::min(n, have()); }
  bool fill(size_t want) {
    while (have() < want && !dry) {
      if (at > 4096) buffer.erase(buffer.begin(), buffer.begin() + at), at = 0;
      size_t old = buffer.size();
      buffer.resize(old + 2048);
      int n = source(reinterpret_cast<char*>(buffer.data() + old), 2048);
      dry = n <= 0;
      buffer.resize(old + std::max(n, 0));
    }
    return have() >= want;
  }
  bool drop(size_t n) {
    while (n) {
      if (!have() && !fill(1)) return false;
      size_t k = std::min(n, have());
      at += k, n -= k;
    }
    return true;
  }
};

uint32_t le(const uint8_t* p, int n) {
  uint32_t v = 0;
  while (n--) v = v << 8 | p[n];
  return v;
}

bool playWav(Reader& in, const Output& output) {
  in.skip(12);
  int format = 0, channels = 0, rate = 0, align = 0, bits = 0;
  while (in.fill(8)) {
    bool samples = !memcmp(in.data(), "data", 4);
    uint32_t size = le(in.data() + 4, 4);
    if (samples) {
      in.skip(8);
      break;
    }
    if (!memcmp(in.data(), "fmt ", 4) && size >= 16 && size < 256 && in.fill(8 + size)) {
      const uint8_t* f = in.data() + 8;
      format = le(f, 2), channels = le(f + 2, 2), rate = le(f + 4, 4), align = le(f + 12, 2), bits = le(f + 14, 2);
    }
    if (!in.drop(8 + size_t(size) + (size & 1))) return false;
  }
  if (rate < 4000 || rate > 96000 || align < 1 || align > 4096 || channels < 1 || channels > 2) return false;
  bool adpcm = format == 0x11 && bits == 4 && channels == 1 && align > 4;
  if (!adpcm && !(format == 1 || format == 0xFFFE)) return false;
  if (!adpcm && (align != channels * bits / 8 || (bits != 8 && bits != 16))) return false;
  std::vector<int16_t> out;
  while (in.fill(1)) {
    out.clear();
    if (adpcm) {
      in.fill(align);
      size_t n = std::min<size_t>(align, in.have());
      if (n < 5) break;
      const uint8_t* p = in.data();
      int value = int16_t(le(p, 2)), index = std::min<int>(p[2], 88);
      out.push_back(value);
      for (size_t i = 4; i < n; i++)
        for (int nibble : {p[i] & 15, p[i] >> 4}) follow(value, index, nibble), out.push_back(value);
      in.skip(n);
    } else {
      in.fill(1024);
      size_t n = in.have() / align;
      if (!n) break;
      n = std::min<size_t>(n, 512);
      const uint8_t* p = in.data();
      for (size_t i = 0; i < n; i++, p += align) {
        int sum = 0;
        for (int c = 0; c < channels; c++) sum += bits == 16 ? int16_t(le(p + 2 * c, 2)) : (p[c] - 128) * 256;
        out.push_back(sum / channels);
      }
      in.skip(n * align);
    }
    if (!output(out.data(), out.size(), rate)) break;
  }
  return true;
}

bool playMp3(Reader& in, const Output& output) {
  if (in.fill(10) && !memcmp(in.data(), "ID3", 3)) {  // pochette et titres
    const uint8_t* p = in.data();
    if (!in.drop(10 + (size_t(p[6]) << 21 | p[7] << 14 | p[8] << 7 | p[9]))) return false;
  }
  auto decoder = std::make_unique<mp3dec_t>();
  auto pcm = std::make_unique<int16_t[]>(MINIMP3_MAX_SAMPLES_PER_FRAME);
  mp3dec_init(decoder.get());
  bool any = false;
  for (int lost = 0; lost < 65536;) {
    in.fill(4096);
    if (!in.have()) break;
    mp3dec_frame_info_t info;
    int n = mp3dec_decode_frame(decoder.get(), in.data(), in.have(), pcm.get(), &info);
    if (!info.frame_bytes) {
      if (in.dry) break;
      lost += in.have() / 2;
      in.skip(in.have() / 2);
      continue;
    }
    in.skip(info.frame_bytes);
    if (!n) {
      lost += info.frame_bytes;
      continue;
    }
    lost = 0;
    any = true;
    if (info.channels == 2)
      for (int i = 0; i < n; i++) pcm[i] = (pcm[2 * i] + pcm[2 * i + 1]) / 2;
    if (!output(pcm.get(), n, info.hz)) break;
  }
  return any;
}

// Un petit synthétiseur à lamelles, pour les jingles MIDI du serveur.
const int SYNTH = 22050;

struct Track {
  size_t at, end;
  uint32_t due = 0;
  uint8_t status = 0;
};
struct Voice {
  int key = -1;
  float phase = 0, step = 0, level = 0, fade = 0;
};

bool playMidi(Reader& in, const Output& output) {
  const size_t MOST = 256 << 10;
  in.fill(MOST);
  const uint8_t* p = in.data();
  size_t size = std::min(in.have(), MOST);
  if (size < 14 || (p[12] & 0x80)) return false;
  auto be = [&](size_t i, int n) {
    uint32_t v = 0;
    while (n--) v = v << 8 | (i < size ? p[i] : 0), i++;
    return v;
  };
  std::vector<Track> tracks;
  for (size_t i = 8 + be(4, 4); i + 8 <= size && tracks.size() < 32;) {
    size_t n = be(i + 4, 4), end = std::min(size, i + 8 + std::min(n, size));
    if (!memcmp(p + i, "MTrk", 4)) tracks.push_back({i + 8, end});
    i += 8 + std::min(n, size);
  }
  auto length = [&](Track& t) {
    uint32_t v = 0;
    for (int k = 0; k < 4 && t.at < t.end; k++) {
      uint8_t c = p[t.at++];
      v = v << 7 | (c & 127);
      if (!(c & 128)) break;
    }
    return v;
  };
  for (Track& t : tracks) t.due = length(t);
  float division = std::max<uint32_t>(1, be(12, 2)), tick = 0.5f * SYNTH / division, wait = 0;
  Voice voices[12];
  uint32_t clock = 0;
  std::vector<int16_t> out(256);

  auto play = [&](int samples) {
    while (samples > 0) {
      int n = std::min<int>(samples, out.size());
      for (int i = 0; i < n; i++) {
        float sum = 0;
        for (Voice& v : voices) {
          if (v.level < 1) continue;
          float s = sinf(v.phase);
          sum += v.level * (s + 0.35f * v.level / 9000 * sinf(v.phase * 4));
          v.phase += v.step;
          if (v.phase > 2 * float(M_PI)) v.phase -= 2 * float(M_PI);
          v.level *= v.fade;
        }
        out[i] = std::clamp(sum, -32000.f, 32000.f);
      }
      if (!output(out.data(), n, SYNTH)) return false;
      samples -= n;
    }
    return true;
  };

  for (uint32_t heard = 0; heard < SYNTH * 300u;) {
    Track* next = nullptr;
    for (Track& t : tracks)
      if (t.at < t.end && (!next || t.due < next->due)) next = &t;
    if (!next) break;
    wait += (next->due - clock) * tick;
    clock = next->due;
    int samples = std::min(wait, SYNTH * 10.f);
    wait -= int(wait);
    heard += samples + 1;
    if (!play(samples)) return true;
    Track& t = *next;
    uint8_t code = p[t.at];
    if (code & 0x80) t.at++;
    else code = t.status;
    if (code == 0xFF) {
      uint8_t kind = t.at < t.end ? p[t.at++] : 0x2F;
      size_t n = length(t);
      if (kind == 0x51 && n == 3) tick = be(t.at, 3) / 1e6f * SYNTH / division;
      t.at = kind == 0x2F ? t.end : std::min(t.end, t.at + n);
    } else if (code >= 0xF0) {
      size_t n = length(t);
      t.at = std::min(t.end, t.at + n);
    } else if (code < 0x80) {
      t.at = t.end;  // fichier abîmé
    } else {
      t.status = code;
      int kind = code >> 4, key = be(t.at, 1), force = be(t.at + 1, 1);
      t.at += kind == 0xC || kind == 0xD ? 1 : 2;
      if (kind == 9 && force) {
        Voice* v = &voices[0];
        for (Voice& o : voices)
          if (o.level < v->level) v = &o;
        *v = {key, 0, 2 * float(M_PI) * 440 * powf(2, (key - 69) / 12.f) / SYNTH, force * 70.f, 0.99985f};
      } else if (kind == 8 || kind == 9) {
        for (Voice& v : voices)
          if (v.key == key) v.key = -1, v.fade = 0.9993f;
      }
    }
    if (t.at < t.end) t.due += length(t);
  }
  return play(SYNTH / 2);  // la dernière note s'éteint
}

}  // namespace

bool decode(const Source& source, const Output& output) {
  Reader in(source);
  if (!in.fill(12)) return false;
  if (!memcmp(in.data(), "RIFF", 4)) return playWav(in, output);
  if (!memcmp(in.data(), "MThd", 4)) return playMidi(in, output);
  return playMp3(in, output);
}

string melody(const std::vector<Note>& notes) {
  const int RATE = 16000;
  string pcm;
  for (Note note : notes) {
    int n = RATE * note.ms / 1000;
    for (int i = 0; i < n; i++) {
      float t = float(i) / RATE, edge = std::min(1.f, std::min(i, n - i) / 60.f);
      float v = note.hertz ? sinf(2 * float(M_PI) * note.hertz * t) * expf(-4 * t) * edge * 14000 : 0;
      put(pcm, uint16_t(int16_t(v)), 2);
    }
  }
  string s = "RIFF";
  put(s, 36 + pcm.size(), 4);
  s += "WAVEfmt ";
  put(s, 16, 4), put(s, 1, 2), put(s, 1, 2), put(s, RATE, 4), put(s, RATE * 2, 4), put(s, 2, 2), put(s, 16, 2);
  s += "data";
  put(s, pcm.size(), 4);
  return s + pcm;
}

// --- jouer ---

void Player::stop() {
  if (!job) return;
  job->stop = true;
  // Un nouveau son ne doit pas se mêler à la fin de l'ancien.
  for (int i = 0; i < 300 && !job->over; i++) pause(10);
}

void Player::run(std::shared_ptr<Job> j, const Source& source) {
  int rate = 0;
  std::vector<int16_t> loud;
  bool ok = decode(source, [&](const int16_t* s, int n, int hz) {
    if (hz != rate) speaker->start(rate = hz);
    float gain = volume / 100.f;
    gain *= gain;  // l'oreille entend le volume ainsi
    loud.resize(n);
    float power = 0;
    for (int i = 0; i < n; i++) {
      power += float(s[i]) * s[i];
      loud[i] = s[i] * gain;
    }
    loudness = std::min(1.f, sqrtf(power / std::max(n, 1)) / 7000);
    speaker->write(loud.data(), n);
    return !j->stop;
  });
  if (rate) speaker->stop();
  loudness = 0;
  j->failed = !ok && !j->stop;
  j->over = true;
}

void Player::play(const string& sound) {
  stop();
  auto j = job = std::make_shared<Job>();
  if (!speaker) {
    j->over = true;
    return;
  }
  auto data = std::make_shared<string>(sound);
  spawn("son", 40960, [this, j, data] {
    size_t at = 0;
    run(j, [&](char* into, int size) {
      int n = std::min<size_t>(size, data->size() - at);
      memcpy(into, data->data() + at, n);
      at += n;
      j->taken = at;
      return n;
    });
  });
}

void Player::stream(const Host& host, const string& path) {
  stop();
  auto j = job = std::make_shared<Job>();
  if (!speaker) {
    j->over = true;
    return;
  }
  // Une réserve entre le réseau, irrégulier, et le haut-parleur, qui n'attend pas.
  struct Tank {
    std::mutex mutex;
    std::condition_variable changed;
    std::vector<char> ring = std::vector<char>(96 << 10);
    size_t from = 0, held = 0;
    bool ended = false, flowing = false;
  };
  auto tank = std::make_shared<Tank>();
  const auto tenth = std::chrono::milliseconds(100);
  spawn("radio", 6144, [j, tank, host, path, tenth] {
    Http http;
    std::vector<char> chunk(2048);
    bool ok = http.open(host, path);
    uint32_t quiet = now() + 30000;
    while (ok && !j->stop && !j->over) {
      int n = http.read(chunk.data(), chunk.size(), 200);
      if (n < 0 || (n == 0 && past(quiet))) break;
      if (n == 0) continue;
      quiet = now() + 30000;
      std::unique_lock<std::mutex> lock(tank->mutex);
      while (tank->held + n > tank->ring.size() && !j->stop && !j->over) tank->changed.wait_for(lock, tenth);
      if (j->stop || j->over) break;
      size_t size = tank->ring.size();
      for (int i = 0; i < n; i++) tank->ring[(tank->from + tank->held++) % size] = chunk[i];
      tank->changed.notify_all();
      quiet = now() + 30000;
    }
    std::lock_guard<std::mutex> lock(tank->mutex);
    tank->ended = true;
    tank->changed.notify_all();
  });
  spawn("son", 40960, [this, j, tank, tenth] {
    run(j, [&](char* into, int size) {
      std::unique_lock<std::mutex> lock(tank->mutex);
      // À sec, on laisse la réserve se refaire plutôt que de hoqueter.
      if (!tank->held) tank->flowing = false;
      while (!j->stop && !tank->ended && tank->held < (tank->flowing ? 1u : 12u << 10)) tank->changed.wait_for(lock, tenth);
      tank->flowing = true;
      int n = j->stop ? 0 : std::min<size_t>(size, tank->held);
      for (int i = 0; i < n; i++) into[i] = tank->ring[(tank->from + i) % tank->ring.size()];
      tank->from = (tank->from + n) % tank->ring.size();
      tank->held -= n;
      j->taken += n;
      tank->changed.notify_all();
      return n;
    });
  });
}

}  // namespace luno
