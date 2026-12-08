#ifndef TEST_BYTEORDER_H
#define TEST_BYTEORDER_H
#include <stdint.h>
static inline uint32_t sys_get_le32(const uint8_t *p)
{ return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24); }
static inline void sys_put_le16(uint16_t v, uint8_t *p)
{ p[0] = v; p[1] = v >> 8; }
static inline void sys_put_le32(uint32_t v, uint8_t *p)
{ for (unsigned i = 0; i < 4; ++i) p[i] = v >> (8 * i); }
static inline void sys_put_le64(uint64_t v, uint8_t *p)
{ for (unsigned i = 0; i < 8; ++i) p[i] = v >> (8 * i); }
#endif
