#include "base.h"

#include <cstdlib>

namespace luno {

static const char ALPHABET[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

string base64(const string& raw) {
  string out;
  for (size_t i = 0; i < raw.size(); i += 3) {
    size_t n = raw.size() - i;
    uint32_t v = uint8_t(raw[i]) << 16 | (n > 1 ? uint8_t(raw[i + 1]) << 8 : 0) | (n > 2 ? uint8_t(raw[i + 2]) : 0);
    out += ALPHABET[v >> 18];
    out += ALPHABET[v >> 12 & 63];
    out += n > 1 ? ALPHABET[v >> 6 & 63] : '=';
    out += n > 2 ? ALPHABET[v & 63] : '=';
  }
  return out;
}

string unbase64(const string& text) {
  string out;
  uint32_t v = 0;
  int bits = 0;
  for (char c : text) {
    int d = c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52 : c == '+' ? 62 : c == '/' ? 63 : -1;
    if (d < 0) continue;
    v = v << 6 | d;
    if ((bits += 6) >= 8) out += char(v >> (bits -= 8) & 255);
  }
  return out;
}

bool starts(const string& s, const char* head) { return s.rfind(head, 0) == 0; }

string between(const string& s, const string& open, const string& close, size_t from) {
  size_t a = s.find(open, from);
  if (a == string::npos) return "";
  a += open.size();
  size_t b = s.find(close, a);
  return b == string::npos ? "" : s.substr(a, b - a);
}

string attribute(const string& tag, const string& name) {
  size_t a = tag.find(" " + name + "=");
  if (a == string::npos || (a += name.size() + 2) >= tag.size()) return "";
  size_t b = tag.find(tag[a], a + 1);
  return b == string::npos ? "" : tag.substr(a + 1, b - a - 1);
}

string escape(const string& text) {
  string out;
  for (char c : text) {
    if (c == '&') out += "&amp;";
    else if (c == '<') out += "&lt;";
    else if (c == '>') out += "&gt;";
    else if (c == '"') out += "&quot;";
    else if (c == '\'') out += "&#39;";
    else out += c;
  }
  return out;
}

int number(const string& s, int otherwise) {
  char* end;
  long v = strtol(s.c_str(), &end, 10);
  return end == s.c_str() ? otherwise : int(v);
}

}  // namespace luno
