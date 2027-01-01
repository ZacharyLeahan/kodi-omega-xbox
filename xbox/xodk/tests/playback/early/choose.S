/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Test title only. Tail calls preserve the caller's stack and cdecl arguments.
 * All modes keep the existing destination prefetch. */
    .data
    .p2align 2
    .globl _p3_mask
_p3_mask:
    .long 0
    .globl _p3_selected
_p3_selected:
    .long 0
    .text
    .p2align 4
    .globl _ff_h264_hl_decode_mb
_ff_h264_hl_decode_mb:
    movl _p3_mask, %eax
    decl %eax
    cmpl $4, %eax
    jae 1f
    testl %eax, %eax
    jne 2f
    movl $1, _p3_selected
2:  jmp _quiet_ff_h264_hl_decode_mb
1:  jmp _old_ff_h264_hl_decode_mb
