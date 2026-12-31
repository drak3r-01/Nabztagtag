// Les trames du serveur : 0x7F, des blocs {type, longueur sur 3 octets, données}, 0xFF.
#pragma once
#include "base.h"

namespace luno {

enum BlockKind : uint8_t { BLOCK_AMBIENT = 4, BLOCK_PROGRAM = 10, BLOCK_SLEEP = 11 };

struct Block {
  uint8_t kind;
  string data;
};
struct Command {
  string verb, value;  // "ST" et l'adresse d'un son, par exemple
};

bool readFrame(const string& raw, std::vector<Block>& blocks);
// Un programme est brouillé : chaque octet dépend du précédent.
std::vector<Command> readProgram(const string& data);

}  // namespace luno
