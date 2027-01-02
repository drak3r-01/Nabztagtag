#include "net.h"

#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/tcp.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <cstring>

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif

namespace luno {

static bool ready(int fd, bool toWrite, int timeoutMs) {
  fd_set set;
  FD_ZERO(&set);
  FD_SET(fd, &set);
  timeval tv{timeoutMs / 1000, (timeoutMs % 1000) * 1000};
  return select(fd + 1, toWrite ? nullptr : &set, toWrite ? &set : nullptr, nullptr, &tv) > 0;
}

bool Conn::open(const string& host, int port, int timeoutMs) {
  close();
  addrinfo hints{}, *found = nullptr;
  hints.ai_family = AF_INET;
  hints.ai_socktype = SOCK_STREAM;
  if (getaddrinfo(host.c_str(), std::to_string(port).c_str(), &hints, &found) || !found) return false;
  int s = socket(found->ai_family, found->ai_socktype, 0);
  bool ok = false;
  if (s >= 0) {
    fcntl(s, F_SETFL, fcntl(s, F_GETFL, 0) | O_NONBLOCK);
    ok = connect(s, found->ai_addr, found->ai_addrlen) == 0;
    if (!ok && errno == EINPROGRESS && ready(s, true, timeoutMs)) {
      int error = 0;
      socklen_t size = sizeof error;
      ok = getsockopt(s, SOL_SOCKET, SO_ERROR, &error, &size) == 0 && error == 0;
    }
    int one = 1;
    setsockopt(s, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
  }
  freeaddrinfo(found);
  if (ok) fd = s;
  else if (s >= 0) ::close(s);
  return ok;
}

int Conn::read(char* into, int size, int timeoutMs) {
  if (fd < 0) return -1;
  if (!ready(fd, false, timeoutMs)) return 0;
  int n = recv(fd, into, size, 0);
  if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)) return 0;
  return n > 0 ? n : -1;
}

bool Conn::write(const string& data) {
  size_t sent = 0;
  while (fd >= 0 && sent < data.size()) {
    int n = send(fd, data.data() + sent, data.size() - sent, MSG_NOSIGNAL);
    if (n > 0) sent += n;
    else if ((errno != EAGAIN && errno != EWOULDBLOCK) || !ready(fd, true, 10000)) return false;
  }
  return fd >= 0;
}

void Conn::close() {
  if (fd >= 0) ::close(fd);
  fd = -1;
}

Host::Host(const string& text) {
  size_t colon = text.find(':');
  name = text.substr(0, colon);
  if (colon != string::npos) port = number(text.substr(colon + 1), 80);
}

bool Http::open(const Host& host, const string& path, const string* body) {
  early.clear();
  left = -1;
  if (!conn.open(host.name, host.port)) return false;
  // HTTP/1.0 : le serveur répond d'un trait, sans découper en morceaux.
  string ask = string(body ? "POST /" : "GET /") + path + " HTTP/1.0\r\nHost: " + host.name + (host.port == 80 ? "" : ":" + std::to_string(host.port)) + "\r\nUser-Agent: Luno\r\n";
  if (body) ask += "Content-Type: application/octet-stream\r\nContent-Length: " + std::to_string(body->size()) + "\r\n";
  if (!conn.write(ask + "\r\n") || (body && !conn.write(*body))) return false;
  char chunk[512];
  uint32_t end = now() + 20000;
  size_t split;
  while ((split = early.find("\r\n\r\n")) == string::npos) {
    int n = past(end) || early.size() > 8192 ? -1 : conn.read(chunk, sizeof chunk, 1000);
    if (n < 0) return false;
    early.append(chunk, n);
  }
  string head = early.substr(0, split + 2);
  early.erase(0, split + 4);
  if (head.size() < 12 || head.compare(9, 3, "200")) return false;
  for (char& c : head) c = tolower(c);
  string length = between(head, "\r\ncontent-length:", "\r\n");
  if (!length.empty()) left = strtoll(length.c_str(), nullptr, 10);
  return true;
}

int Http::read(char* into, int size, int timeoutMs) {
  if (left == 0) return -1;
  int n;
  if (!early.empty()) {
    n = std::min<int>(size, early.size());
    memcpy(into, early.data(), n);
    early.erase(0, n);
  } else {
    n = conn.read(into, size, timeoutMs);
  }
  if (n > 0 && left > 0) left = std::max<int64_t>(0, left - n);
  return n;
}

struct Fetch::State {
  std::atomic<bool> done{false};
  bool ok = false;
  string data;
};

Fetch::Fetch(const Host& host, const string& path, string body, size_t limit) : state(std::make_shared<State>()) {
  auto s = state;  // la tâche peut survivre à celui qui a demandé
  spawn("fetch", 8192, [s, host, path, body, limit] {
    Http http;
    bool ok = http.open(host, path, body.empty() ? nullptr : &body);
    std::vector<char> chunk(2048);
    uint32_t quiet = now() + 15000;
    while (ok) {
      int n = http.read(chunk.data(), chunk.size(), 1000);
      if (n < 0) break;
      if (n > 0) quiet = now() + 15000;
      s->data.append(chunk.data(), n);
      if (s->data.size() > limit || past(quiet)) ok = false;
    }
    s->ok = ok;
    s->done = true;
  });
}

bool Fetch::done() const { return state->done; }
bool Fetch::ok() const { return state->done && state->ok; }
const string& Fetch::data() const { return state->data; }

}  // namespace luno
