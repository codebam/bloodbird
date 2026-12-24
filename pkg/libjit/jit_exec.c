#define _GNU_SOURCE
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

typedef int64_t (*jit_fn_0)(void);
typedef int64_t (*jit_fn_1)(int64_t);
typedef int64_t (*jit_fn_2)(int64_t, int64_t);
typedef int64_t (*jit_fn_3)(int64_t, int64_t, int64_t);

static void *jit_alloc_exec(const uint8_t *code, size_t len, size_t *out_alloc) {
    if (code == NULL || len == 0) {
        return NULL;
    }
    long page = sysconf(_SC_PAGESIZE);
    size_t page_size = (page > 0) ? (size_t)page : 4096u;
    size_t alloc_len = ((len + page_size - 1u) / page_size) * page_size;
    void *mem = mmap(NULL, alloc_len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (mem == MAP_FAILED) {
        return NULL;
    }
    memcpy(mem, code, len);
    if (mprotect(mem, alloc_len, PROT_READ | PROT_EXEC) != 0) {
        munmap(mem, alloc_len);
        return NULL;
    }
    *out_alloc = alloc_len;
    return mem;
}

int64_t bloodbird_jit_run_i64_0(const uint8_t *code, size_t len) {
    size_t alloc_len = 0;
    void *mem = jit_alloc_exec(code, len, &alloc_len);
    if (mem == NULL) return 0;
    int64_t res = ((jit_fn_0)mem)();
    munmap(mem, alloc_len);
    return res;
}

int64_t bloodbird_jit_run_i64_1(const uint8_t *code, size_t len, int64_t a0) {
    size_t alloc_len = 0;
    void *mem = jit_alloc_exec(code, len, &alloc_len);
    if (mem == NULL) return 0;
    int64_t res = ((jit_fn_1)mem)(a0);
    munmap(mem, alloc_len);
    return res;
}

int64_t bloodbird_jit_run_i64_2(const uint8_t *code, size_t len, int64_t a0, int64_t a1) {
    size_t alloc_len = 0;
    void *mem = jit_alloc_exec(code, len, &alloc_len);
    if (mem == NULL) return 0;
    int64_t res = ((jit_fn_2)mem)(a0, a1);
    munmap(mem, alloc_len);
    return res;
}

int64_t bloodbird_jit_run_i64_3(const uint8_t *code, size_t len, int64_t a0, int64_t a1, int64_t a2) {
    size_t alloc_len = 0;
    void *mem = jit_alloc_exec(code, len, &alloc_len);
    if (mem == NULL) return 0;
    int64_t res = ((jit_fn_3)mem)(a0, a1, a2);
    munmap(mem, alloc_len);
    return res;
}
