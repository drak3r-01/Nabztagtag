/* An update file is the new app slot followed by its Ed25519 signature
 * (64 bytes over the whole slot, header included). */
#ifndef UPDATE_H
#define UPDATE_H
#include <stdint.h>
#include "../boot/slots.h"

/* Checks the signature, then writes the app slot. work must hold 2 * len bytes.
 * 0: written. -1: refused, nothing touched. Other: see app_write. */
int update_apply(const uint8_t *file, uint32_t len, const uint8_t pubkey[32],
                 uint8_t *work, const struct flash_ops *flash);
#endif
