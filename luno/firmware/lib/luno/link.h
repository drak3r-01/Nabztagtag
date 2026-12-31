// La liaison avec le serveur : une connexion gardée ouverte, dans sa propre tâche.
#pragma once
#include <atomic>
#include <deque>
#include <mutex>

#include "net.h"

namespace luno {

struct Packet {
  string frame;
  bool urgent;       // à faire tout de suite, sinon quand il est libre
  uint32_t expires;  // en ms, 0 : jamais
};

class Link {
 public:
  void start(const string& server, const string& mac);
  bool online() const { return ready; }
  bool next(Packet& packet);
  void click(int count);
  void ears(int left, int right);
  Host web() const { return server; }
  const string& mac() const { return id; }
  // Ce qu'il dit de lui au serveur (page « Système »).
  void describe(const string& name, const string& value);

 private:
  void live();
  bool handle(const string& stanza);
  void send(const string& text);
  string me() const { return id + "@" + domain + "/idle"; }
  Host server;
  string id, domain;
  Conn conn;
  std::mutex writing, reading;
  std::atomic<bool> ready{false};
  std::deque<Packet> packets;
  std::map<string, string> facts;
};

// Coupe le premier élément complet du début de `buffer` ; vide s'il en manque.
string nextStanza(string& buffer);

}  // namespace luno
