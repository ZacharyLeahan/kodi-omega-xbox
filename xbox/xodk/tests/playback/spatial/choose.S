/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Diagnostic tail dispatch, no stack, no callee-saved registers touched.
 * p3_mask is fixed throughout a single-threaded decoder's lifetime.
 * Record every selected bit in the runner's existing per-pass sentinel. */
    .data
    .p2align 2
    .globl _p3_mask
_p3_mask:
    .long 0
    .globl _p3_selected
_p3_selected:
    .long 0

    .text
    .macro choose function, bit
    .p2align 4
    .globl _\function
_\function:
    movl _p3_mask, %eax
    andl $\bit, %eax
    orl %eax, _p3_selected
    testl %eax, %eax
    jne 1f
    jmp _base_\function
1:  jmp _test_\function
    .endm

    choose ff_h264_init_cabac_states, 1
    choose ff_h264_decode_mb_cabac, 1
    choose ff_h264_hl_decode_mb, 2
