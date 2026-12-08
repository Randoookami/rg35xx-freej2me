#ifndef PCM10_RGB565_H
#define PCM10_RGB565_H
#include <stddef.h>
#include <stdint.h>

/* Decode a complete RGB565LE frame to native-endian RGB565.
 * src and dst must not overlap. Returns 0 on invalid shape or length,
 * without touching dst or output dimensions. No allocation. */
int pcm10_rgb565(const uint8_t *src, size_t bytes, uint16_t *dst, size_t capacity,
                 unsigned w, unsigned h, unsigned rotation,
                 unsigned *out_w, unsigned *out_h);
#endif
