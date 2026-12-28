/* SPDX-License-Identifier: MIT
 * The unit's programs are built without a C library. BearSSL asks for <string.h>: these five are all it uses, and
 * vendor/openihu-sdk/crt/crt0.c has them. */
#pragma once
#include <stddef.h>
void *memcpy(void *to, const void *from, size_t n);
void *memmove(void *to, const void *from, size_t n);
void *memset(void *to, int value, size_t n);
int memcmp(const void *a, const void *b, size_t n);
size_t strlen(const char *s);
