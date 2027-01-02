#include "brain.h"

#include <algorithm>

namespace luno {

// Ses petits sons à lui.
static const std::vector<Note> HELLO{{523, 110}, {659, 110}, {880, 260}}, TICK{{988, 70}}, TWICE{{784, 70}, {1175, 120}}, EARS{{660, 90}, {550, 140}}, SEEN{{880, 80}, {1320, 160}},
    END{{660, 90}, {440, 140}}, NO{{220, 220}};

Touch::Press Touch::tick(bool down) {
  uint32_t t = now();
  Press out = NONE;
  if (down != was) {
    was = down;
    if (down) count++;
    else if (spent) spent = false, count = 0;
    since = t;
  } else if (count && !spent) {
    if (down && t - since >= 900) out = LONG, spent = true;
    if (!down && t - since >= 350) out = count == 1 ? CLICK : DOUBLE, count = 0;
  }
  return out;
}

Brain::Brain(Speaker* speaker, Parts parts) : player(speaker), parts(parts), dance(ears, lights) { dance.setPalette(0); }

void Brain::begin(const string& server, const string& mac) {
  nextStretch = now() + 20 * 60000;
  player.play(melody(HELLO));
  link.start(server, mac);
}

// --- ce que le serveur envoie ---

void Brain::receive(const string& raw) {
  std::vector<Block> blocks;
  if (!readFrame(raw, blocks)) return say("trame illisible");
  std::vector<Command> commands;
  for (Block& b : blocks) {
    if (b.kind == BLOCK_AMBIENT) ambient(b.data);
    if (b.kind == BLOCK_SLEEP && !b.data.empty()) sleep(b.data[0]);
    if (b.kind == BLOCK_PROGRAM) commands = readProgram(b.data);
  }
  if (!commands.empty()) run(std::move(commands));
}

void Brain::ambient(const string& data) {
  bool move = false;
  for (size_t i = 4; i + 1 < data.size(); i += 2) {
    int service = uint8_t(data[i]), value = uint8_t(data[i + 1]);
    if (service == 0) lights.shown.erase(value);
    else if (service == EAR_LEFT) own[LEFT] = value % HOLES, move = true;
    else if (service == EAR_RIGHT) own[RIGHT] = value % HOLES, move = true;
    else lights.shown[service] = value;
  }
  if (move && !sleeping && state == IDLE) rest();
}

void Brain::rest() {
  for (int i : {RIGHT, LEFT})
    if (ears.position(i) != own[i]) ears.go(i, own[i]);
}

void Brain::sleep(bool on) {
  if (on == sleeping) return;
  halt();
  interactive = false;
  program.clear(), sounds.clear(), answer.reset();
  state = IDLE;
  sleeping = on;
  if (on) ears.go(LEFT, 10), ears.go(RIGHT, 10);
  else rest();
}

// --- les programmes ---

static string path(const string& value) { return starts(value, "broadcast/") ? value.substr(10) : value; }

void Brain::run(std::vector<Command> commands) {
  halt();
  program = std::move(commands);
  at = 0;
  sounds.clear();
  for (Command& c : program)
    if ((c.verb == "MU" || c.verb == "MC" || c.verb == "CH") && !sounds.count(c.value)) sounds[c.value] = std::make_unique<Fetch>(link.web(), path(c.value));
  state = LOAD;
}

void Brain::halt() {
  player.stop();
  dance.stop();
  stretching = false, streaming = false;
}

void Brain::finish() {
  program.clear(), sounds.clear();
  if (interactive) return askNext("&st=done");
  state = IDLE;
  if (!sleeping) rest();
}

void Brain::askNext(const string& event) {
  answer = std::make_unique<Fetch>(link.web(), "vl/itmode.jsp?sn=" + link.mac() + event);
  state = ASK;
}

void Brain::step() {
  if (at >= program.size()) return finish();
  Command c = program[at++];
  auto sound = [&]() -> const string* {
    auto it = sounds.find(c.value);
    return it != sounds.end() && it->second->ok() ? &it->second->data() : nullptr;
  };
  if (c.verb == "MU" || c.verb == "MC") {
    if (const string* s = sound()) player.play(*s);
  } else if (c.verb == "MW") {
    state = SOUND_WAIT;
  } else if (c.verb == "ST" || c.verb == "SP" || c.verb == "MS") {
    player.stream(link.web(), path(c.value));
    if (c.verb != "MS") state = SOUND, streaming = true;
  } else if (c.verb == "CH") {
    if (const string* s = sound()) dance.start(*s), state = DANCE;
  } else if (c.verb == "WT") {
    until = now() + std::clamp(number(c.value), 0, 600000), state = DELAY;
  } else if (c.verb == "PL") {
    dance.setPalette(number(c.value));
  } else if (c.verb == "CL") {
    uint32_t v = strtoul(c.value.c_str(), nullptr, 10);
    dance.palette[v >> 24 & 7] = {uint8_t(v >> 16), uint8_t(v >> 8), uint8_t(v)};
  } else if (c.verb == "IS") {
    interactive = true, mask = 0, canRecord = true;
    askNext("&st=start");
  } else if (c.verb == "IE") {
    interactive = false;
    program.clear();
  } else if (c.verb == "IC") {
    if (starts(c.value, "int.mask=")) mask = number(c.value.substr(9));
    if (starts(c.value, "record.enabled=")) canRecord = c.value == "record.enabled=true";
  }
}

// --- ce que font les gens ---

void Brain::press(Touch::Press p) {
  if (p == Touch::NONE) return;
  bool listen = p == Touch::LONG && parts.mic && !sleeping && (!interactive || canRecord);
  if (p == Touch::LONG && !listen) {
    if (!sleeping && state == IDLE) player.play(melody(NO));
    return;
  }
  if (listen) {
    halt();
    interactive = false;
    program.clear(), sounds.clear(), answer.reset();
    {
      std::lock_guard<std::mutex> lock(voice);
      recorder = Recorder();
    }
    samples = 0;
    state = RECORD;
    until = now() + 8000;
    parts.listen(true);
    return;
  }
  int count = p == Touch::CLICK ? 1 : 2;
  joyUntil = now() + 1500, joy = true;
  if (interactive) {
    if (mask & 1) return;
    int bytes = player.bytes();
    halt();
    program.clear(), sounds.clear();
    return askNext("&st=btn&btn=" + std::to_string(count) + "&pos=" + std::to_string(bytes));
  }
  bool busy = state != IDLE;
  if (busy) halt(), finish();
  if (!sleeping) player.play(melody(count == 1 ? TICK : TWICE));
  if (link.online()) link.click(count);
  else if (!busy && !sleeping) dance.start(stretch()), stretching = true;  // même sans serveur, il répond
}

void Brain::tag(const string& hex) {
  bool same = hex == lastTag && !past(tagAt + 2000);  // laissée posée, elle ne compte qu'une fois
  lastTag = hex, tagAt = now();
  if (same || (interactive && (mask & 8))) return;
  if (!sleeping && state == IDLE) player.play(melody(SEEN));
  joyUntil = now() + 1500, joy = true;
  if (!link.online() || upload) return;
  if (interactive) {
    halt();
    return askNext("&st=rfid&t=" + hex);
  }
  upload = std::make_unique<Fetch>(link.web(), "vl/rfid.jsp?sn=" + link.mac() + "&t=" + hex);
}

void Brain::someone(bool here) {
  if (here && !present && left && past(left + 20 * 60000) && !sleeping && state == IDLE) {
    ears.nudge(LEFT, HOLES, false), ears.nudge(RIGHT, HOLES, true);
    joyUntil = now() + 4000, joy = true;
  }
  if (present && !here) left = std::max<uint32_t>(now(), 1);
  present = here;
}

void Brain::heard(const int16_t* data, int n) {
  std::lock_guard<std::mutex> lock(voice);
  if (samples + n > 8 * VOICE_RATE + 4000) return;
  recorder.add(data, n);
  samples += n;
}

// --- à chaque instant ---

void Brain::tick(bool touch, const float angles[2]) {
  ears.tick(angles);
  bool turned = ears.touched();
  for (int i : {RIGHT, LEFT}) {  // au démarrage, il redresse ses oreilles
    if (ears.present(i) && !known[i]) ears.go(i, own[i]);
    known[i] = ears.present(i);
  }

  Packet p;
  while (link.next(p)) {
    if (p.urgent) receive(p.frame);
    else if (queue.size() < 10) queue.push_back(p);
  }

  Touch::Press pressed = head.tick(touch);
  if (state != RECORD) press(pressed);

  if (turned && !sleeping) {
    if (interactive) {
      if (!(mask & (ears.turned == LEFT ? 2 : 4))) {
        int bytes = player.bytes();
        halt();
        askNext(string(ears.turned == LEFT ? "&st=ear&el=1&er=0" : "&st=ear&el=0&er=1") + "&pos=" + std::to_string(bytes));
      }
    } else if (state == IDLE) {
      own[LEFT] = ears.position(LEFT), own[RIGHT] = ears.position(RIGHT);
      player.play(melody(EARS));
      link.ears(own[LEFT], own[RIGHT]);
    }
  }

  if (upload && upload->done()) {
    string data = upload->ok() ? upload->data() : "";
    upload.reset();
    if (starts(data, "\x7f")) receive(data);
  }

  switch (state) {
    case IDLE:
      while (!queue.empty() && !sleeping && !stretching) {
        Packet next = queue.front();
        queue.pop_front();
        if (next.expires && past(next.expires)) continue;
        receive(next.frame);
        break;
      }
      if (state == IDLE && !sleeping && past(nextStretch)) {
        auto it = lights.shown.find(TAICHI);
        int often = it == lights.shown.end() ? 0 : it->second;  // 0 jamais, 40 parfois, 255 souvent
        nextStretch = now() + (often > 200 ? 15 : often > 60 ? 40 : 90) * 60000u + pick(20 * 60000);
        if (often) dance.start(stretch()), stretching = true;
      }
      if (stretching && !dance.running()) {
        stretching = false;
        if (!sleeping) rest();
      }
      break;
    case LOAD: {
      bool all = true;
      for (auto& s : sounds) all = all && s.second->done();
      if (all) state = RUN;
      break;
    }
    case RUN:
      for (int i = 0; i < 20 && state == RUN; i++) step();
      break;
    case SOUND:
    case SOUND_WAIT:
      if (!player.busy()) streaming = false, state = RUN;
      break;
    case DANCE:
      if (dance.wantsJingle) dance.wantsJingle = false, player.play(melody(HELLO));
      if (!dance.running()) state = RUN;
      break;
    case DELAY:
      if (past(until)) state = RUN;
      break;
    case RECORD:
      if (!touch || past(until)) {
        parts.listen(false);
        string wav;
        {
          std::lock_guard<std::mutex> lock(voice);
          wav = recorder.finish();
        }
        state = IDLE;
        player.play(melody(samples > VOICE_RATE / 3 ? END : NO));
        if (samples > VOICE_RATE / 3 && link.online()) upload = std::make_unique<Fetch>(link.web(), "vl/record.jsp?sn=" + link.mac() + "&m=0", wav);
      }
      break;
    case ASK:
      if (answer->done()) {
        string data = answer->ok() ? answer->data() : "";
        answer.reset();
        std::vector<Block> blocks;
        bool good = readFrame(data, blocks) && !blocks.empty();
        if (good) receive(data);
        if (!good || state == ASK) interactive = false, finish();
      }
      break;
  }
  if (state == DANCE || stretching) dance.tick(!player.busy());
  face();
}

void Brain::face() {
  if (joy && past(joyUntil)) joy = false;
  float level = player.level();
  eyes.voice = level;
  eyes.mood = state == RECORD ? Mood::LISTENING
              : sleeping      ? Mood::SLEEPY
              : streaming     ? Mood::TALKING
              : joy           ? Mood::HAPPY
              : state == LOAD || state == ASK || upload ? Mood::THINKING
              : state == DANCE || stretching ? Mood::HAPPY
                                             : Mood::CALM;
  eyes.tick();
}

Strip Brain::strip() const {
  uint32_t t = now();
  std::array<Rgb, ZONES> z{};
  Lights::Halo halo = Lights::PLAIN;
  float level = player.level();
  if (state == RECORD) {
    z.fill({});
    z[NOSE] = z[BASE] = {255, 30, 30};
  } else if (state == DANCE || stretching) {
    z = lights.dance;
  } else if (streaming || (state == SOUND_WAIT && player.busy())) {
    const Rgb a = dance.palette[t / 4000 % 7], b = dance.palette[(t / 4000 + 2) % 7];
    z[BASE] = a, halo = Lights::VOICE;
    for (int i = 0; i < 3; i++) z[BELLY_LEFT + i] = scale(b, 0.1f + level * (i == 1 ? 1.f : 0.65f));
    z[NOSE] = scale(a, level);
  } else if (sleeping) {
    // noir : on dort
  } else if (!link.online()) {
    z[BASE] = {40, 90, 255}, halo = Lights::SPIN;  // il cherche le serveur
  } else {
    lights.ambient(t, z);
    if (upload || state == LOAD || state == ASK) z[BASE] = {200, 60, 255}, halo = Lights::SPIN;
  }
  Strip s = Lights::paint(z, halo, level, t);
  for (int eye = 0; eye < 2; eye++) s[4 + HALO + eye] = scale(eyes.colour, eyes.open(eye));
  return s;
}

}  // namespace luno
