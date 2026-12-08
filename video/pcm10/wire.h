#ifndef PCM10_WIRE_H
#define PCM10_WIRE_H
#include <stddef.h>
#include <stdint.h>
#define PCM10_ARG "PCM10-RGB565LE-1"
#define PCM10_READY "+PCM10:RGB565LE:1\n"
#define PCM10_STARTUP_MS 30000
#define PCM10_FRAME_MS 5000
int64_t pcm10_deadline(unsigned timeout_ms);
int pcm10_read_exact(int fd, void *buffer, size_t size, int64_t deadline);
int pcm10_read_ready(int fd, int64_t deadline);
int pcm10_shape(unsigned w,unsigned h,unsigned rotation,size_t capacity,size_t *bytes);
#endif
