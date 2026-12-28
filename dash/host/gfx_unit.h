/* SPDX-License-Identifier: MIT */
#pragma once
#include "out.h"
void core_lock(void);                    /* around every call of the painter (dash.h) */
void core_unlock(void);
int gfx_start(u32 limit_ms);             /* 1: a run was begun in its thread; 0 ms: it goes on until gfx_stop */
void gfx_stop(void);                     /* asks it to end */
int gfx_busy(void);
void gfx_status(out_ctl *to);
