// Ce qui remplace la carte quand le programme tourne sur un PC.
#pragma once
#include <chrono>
#include <cstdio>
#include <random>
#include <thread>

#include "../lib/luno/brain.h"

namespace luno {
float speed = 1;  // pour les essais, le temps peut filer plus vite
uint32_t now() {
  static const auto start = std::chrono::steady_clock::now();
  return uint32_t(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count() * speed) + 0xFFFF0000u;  // passe par zéro au bout d'une minute
}
void pause(uint32_t ms) { std::this_thread::sleep_for(std::chrono::microseconds(int64_t(ms * 1000 / speed))); }
void spawn(const char*, int, std::function<void()> work) { std::thread(std::move(work)).detach(); }
void say(const string& line) { printf("luno: %s\n", line.c_str()), fflush(stdout); }
uint32_t dice() {
  static std::mt19937 r(std::random_device{}());
  return r();
}

// Des oreilles qui tournent, des moteurs qu'on peut bloquer ou tourner à la main.
struct FakeEars {
  float angle[2] = {0.3f, 0.8f};
  bool jammed = false;
  uint32_t last = now();
  void tick(const Ears& e) {
    uint32_t t = now();
    float dt = std::min<uint32_t>(t - last, 100) / 1000.f;
    last = t;
    for (int i = 0; i < 2; i++) {
      if (!jammed) angle[i] += e.motor(i) * dt / 2.7f;
      angle[i] -= floorf(angle[i]);
    }
  }
};

struct FakeSpeaker : Speaker {
  std::atomic<long> samples{0};
  std::atomic<int> rate{0}, starts{0};
  std::atomic<bool> on{false};
  void start(int hz) override { rate = hz, starts++, on = true; }
  void write(const int16_t*, int n) override { samples += n, pause(n * 1000 / rate); }
  void stop() override { on = false; }
};
}  // namespace luno
