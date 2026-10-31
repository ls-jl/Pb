/* SPDX-License-Identifier: GPL-2.0-only */
/* This is an ABI tail transfer, not a C wrapper relying on sibling-call opts.
 * On entry LR belongs to the core DMA-fence caller. Once call_rcu can run the
 * last callback, no return address/instruction remains in this module here.
 */
#ifndef CONFIG_ARM64
#error "Fence release trampoline requires the measured ARM64 profile"
#endif
#ifdef CONFIG_CFI_CLANG
#error "Fence release trampoline needs a separately validated CFI profile"
#endif

.text
.p2align 2
.global pen_mali_fence_release
.type pen_mali_fence_release, %function
pen_mali_fence_release:
	hint #34 /* BTI c; an architectural NOP on the older non-BTI CPUs. */
	sub x0, x0, #16
	adrp x1, pen_mali_fence_free_rcu
	add x1, x1, :lo12:pen_mali_fence_free_rcu
	b call_rcu
.size pen_mali_fence_release, .-pen_mali_fence_release
.section .note.GNU-stack,"",%progbits
