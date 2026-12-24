#define _GNU_SOURCE
#include <stddef.h>
#include <stdint.h>
#include <sys/prctl.h>
#include <linux/filter.h>
#include <linux/seccomp.h>

int32_t bloodbird_sandbox_has_seccomp(void) {
    int rc = prctl(PR_GET_SECCOMP, 0, 0, 0, 0);
    return (rc >= 0) ? 1 : 0;
}

int32_t bloodbird_sandbox_set_no_new_privs(void) {
    return prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0);
}

int32_t bloodbird_sandbox_install_bpf(const uint8_t *prog_bytes, uint64_t byte_len) {
    if (prog_bytes == NULL || byte_len == 0) {
        return -1;
    }
    size_t insn_size = sizeof(struct sock_filter);
    if (insn_size == 0 || (byte_len % insn_size) != 0) {
        return -1;
    }
    uint64_t insn_count = byte_len / insn_size;
    if (insn_count == 0 || insn_count > 65535) {
        return -1;
    }
    struct sock_fprog prog;
    prog.len = (unsigned short)insn_count;
    prog.filter = (struct sock_filter *)(uintptr_t)prog_bytes;
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &prog, 0, 0);
}
