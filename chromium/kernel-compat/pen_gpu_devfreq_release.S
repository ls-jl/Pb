/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef CONFIG_ARM64
#error "Devfreq release requires the audited ARM64 profile"
#endif
#ifdef CONFIG_CFI_CLANG
#error "Devfreq release needs a separately validated CFI profile"
#endif
.text
.p2align 2
.global pen_gpu_devfreq_core_exit
.type pen_gpu_devfreq_core_exit, %function
pen_gpu_devfreq_core_exit:
	hint #34 /* BTI c; NOP on the older CPUs. */
	stp x29, x30, [sp, #-16]!
	mov x29, sp
	bl pen_gpu_devfreq_prepare_core_exit
	ldp x29, x30, [sp], #16
	cbz x0, 1f
	adrp x1, pen_gpu_devfreq_core_exit_rcu
	add x1, x1, :lo12:pen_gpu_devfreq_core_exit_rcu
	/* Original core LR restored: no helper return address after scheduling. */
	b call_rcu
1:
	ret
.size pen_gpu_devfreq_core_exit, .-pen_gpu_devfreq_core_exit
.section .note.GNU-stack,"",%progbits
