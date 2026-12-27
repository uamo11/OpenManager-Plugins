// The programs that run inside the kernel. They only look: nothing here changes what an app does.
// No kernel headers and no types of the kernel (BTF, only since Android 13): only arguments whose layout is the same from 4.14 on, and the loader
// checks each one with an action of its own before trusting it.
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
#define SEC(n) __attribute__((section(n), used))
#define INLINE static __attribute__((always_inline)) inline
// The old way to declare a map: with the new one, aya gives types to kernels before 4.18, which refuse them.
struct map { u32 type, key, value, entries, flags; };
#define MAP(name, t, k, v, n) struct map name SEC("maps") = {.type = t, .key = k, .value = v, .entries = n}
static void *(*map_lookup)(void *, const void *) = (void *)1;
static long (*map_update)(void *, const void *, const void *, u64) = (void *)2;
static u64 (*ktime_ns)(void) = (void *)5;
static u64 (*pid_tgid)(void) = (void *)14;
static u64 (*uid_gid)(void) = (void *)15;
static long (*get_comm)(void *, u32) = (void *)16;
static long (*perf_output)(void *, void *, u64, void *, u64) = (void *)25;
static long (*read_user)(void *, u32, const void *) = (void *)112;
static long (*read_kernel)(void *, u32, const void *) = (void *)113;
static long (*read_user_str)(void *, u32, const void *) = (void *)114;
static long (*read_kernel_str)(void *, u32, const void *) = (void *)115;

enum { OPEN = 1, UNLINK, RMDIR, MKDIR, RENAME, CHMOD, CONNECT, SENDTO, BIND, CRED, EXEC, FORK, EXIT };
#define TEXT 256
struct event { u64 ns; u32 pid, tid, uid, kind; u64 a, b; char comm[16]; char text[TEXT]; char text2[TEXT]; };
#define SMALL (sizeof(struct event) - TEXT)

MAP(EVENTS, 4, 4, 4, 0);
MAP(SCRATCH, 6, 4, sizeof(struct event), 1);
MAP(UIDS, 1, 4, 4, 1024);
struct rule { u32 kind, first, second, form; };
MAP(CALLS, 1, 4, sizeof(struct rule), 64);
// Offsets of the fields of the tracepoints, which the loader reads from their format.
MAP(OFFSETS, 2, 4, 4, 8);
struct call { u32 uid, code; char name[128]; };
MAP(BINDER, 9, sizeof(struct call), 8, 8192);

#if defined(ARM64)
#define A1(c) ((c)[0])
#define A2(c) ((c)[1])
#define A3(c) ((c)[2])
#define A4(c) ((c)[3])
#define A5(c) ((c)[4])
#else
#define A1(c) ((c)[14])
#define A2(c) ((c)[13])
#define A3(c) ((c)[12])
#define A4(c) ((c)[11])
#define A5(c) ((c)[9])
#endif
#define P(x) ((const void *)(x))

INLINE struct event *start(u32 kind) {
    u32 uid = uid_gid(), zero = 0;
    if (!map_lookup(&UIDS, &uid)) return 0;
    struct event *e = map_lookup(&SCRATCH, &zero);
    if (!e) return 0;
    u64 id = pid_tgid();
    e->ns = ktime_ns(); e->pid = id >> 32; e->tid = id; e->uid = uid; e->kind = kind; e->a = 0; e->b = 0;
    e->text[0] = 0; e->text2[0] = 0;
    get_comm(e->comm, sizeof e->comm);
    return e;
}
INLINE int send(void *c, struct event *e, u64 size) { perf_output(c, &EVENTS, 0xffffffffULL, e, size); return 0; }
// struct filename starts with the pointer to its name.
INLINE void name_of(char *to, u64 filename) { const char *p = 0; read_kernel(&p, sizeof p, P(filename)); read_kernel_str(to, TEXT, p); }

#define PATH_K(fn, kind, arg, extra) SEC("kprobe/" #fn) int fn(u64 *c) { struct event *e = start(kind); if (!e) return 0; e->a = extra; name_of(e->text, arg); return send(c, e, SMALL); }
#define PATH_U(fn, kind, arg, extra) SEC("kprobe/" #fn) int fn(u64 *c) { struct event *e = start(kind); if (!e) return 0; e->a = extra; read_user_str(e->text, TEXT, P(arg)); return send(c, e, SMALL); }
SEC("kprobe/open_k") int open_k(u64 *c) {
    struct event *e = start(OPEN); if (!e) return 0;
    u32 flags = 0; read_kernel(&flags, 4, P(A3(c))); e->a = flags; name_of(e->text, A2(c)); return send(c, e, SMALL);
}
PATH_K(unlink_k, UNLINK, A2(c), 0)
PATH_U(unlink_u, UNLINK, A2(c), 0)
PATH_K(rmdir_k, RMDIR, A2(c), 0)
PATH_U(rmdir_u, RMDIR, A2(c), 0)
PATH_K(mkdir_k, MKDIR, A2(c), A3(c))
PATH_U(mkdir_u, MKDIR, A2(c), A3(c))
PATH_U(chmod_u, CHMOD, A2(c), A3(c))
SEC("kprobe/rename_k") int rename_k(u64 *c) { struct event *e = start(RENAME); if (!e) return 0; name_of(e->text, A2(c)); name_of(e->text2, A4(c)); return send(c, e, sizeof *e); }
SEC("kprobe/rename_u") int rename_u(u64 *c) { struct event *e = start(RENAME); if (!e) return 0; read_user_str(e->text, TEXT, P(A2(c))); read_user_str(e->text2, TEXT, P(A4(c))); return send(c, e, sizeof *e); }

// A socket address goes as it is in text: a is its length.
#define ADDR(fn, kind, read, arg, len) SEC("kprobe/" #fn) int fn(u64 *c) { struct event *e = start(kind); if (!e) return 0; e->a = (u32)len; if (!arg) return 0; read(e->text, 110, P(arg)); return send(c, e, SMALL); }
ADDR(connect_u, CONNECT, read_user, A2(c), A3(c))
ADDR(bind_u, BIND, read_user, A2(c), A3(c))
ADDR(sendto_u, SENDTO, read_user, A5(c), 28)

// struct cred: the count of its users, of 4 bytes up to 6.6 and 8 later, and then uid, gid, suid, sgid, euid.
#define CREDS(fn, at) SEC("kprobe/" #fn) int fn(u64 *c) { struct event *e = start(CRED); if (!e) return 0; u32 v[5] = {}; read_kernel(v, sizeof v, P(A1(c) + at)); if (v[0] == e->uid && v[4] == e->uid) return 0; e->a = v[0]; e->b = v[4]; return send(c, e, SMALL); }
CREDS(cred_4, 4)
CREDS(cred_8, 8)

INLINE u32 offset(u32 i) { u32 *v = map_lookup(&OFFSETS, &i); return v ? *v : 0; }
SEC("tracepoint/exec_t") int exec_t(void *c) {
    struct event *e = start(EXEC); if (!e) return 0;
    u32 loc = 0; read_kernel(&loc, 4, (char *)c + offset(0)); read_kernel_str(e->text, TEXT, (char *)c + (loc & 0xffff)); return send(c, e, SMALL);
}
SEC("tracepoint/fork_t") int fork_t(void *c) {
    struct event *e = start(FORK); if (!e) return 0;
    u32 child = 0; read_kernel(&child, 4, (char *)c + offset(1)); e->a = child; return send(c, e, SMALL);
}
SEC("tracepoint/exit_t") int exit_t(void *c) {
    u64 id = pid_tgid(); if ((u32)id != id >> 32) return 0;
    struct event *e = start(EXIT); return e ? send(c, e, SMALL) : 0;
}

// For what the kernel functions of this phone do not show: the entry of the calls in CALLS.
SEC("tracepoint/calls_t") int calls_t(void *c) {
    struct { u64 common; long id; u64 arg[6]; } *t = c; u32 id = t->id;
    struct rule *r = map_lookup(&CALLS, &id); if (!r) return 0;
    u32 kind = r->kind, first = r->first, second = r->second, form = r->form;
    // One call deletes files and folders: second says which of them are wanted here.
    if (form == 3) { int folder = (t->arg[2] & 0x200) != 0; if (!(second & (folder ? 2 : 1))) return 0; kind = folder ? RMDIR : UNLINK; second = 7; }
    struct event *e = start(kind); if (!e) return 0;
    // Chosen in the second text, not in the stack: old kernels refuse a place of it that is not fixed.
    u64 *v = (u64 *)e->text2; v[0] = t->arg[0]; v[1] = t->arg[1]; v[2] = t->arg[2]; v[3] = t->arg[3]; v[4] = t->arg[4]; v[5] = 28; v[6] = v[7] = 0;
    u64 one = v[first & 7], two = v[second & 7]; e->text2[0] = 0;
    if (form == 1) { if (!one) return 0; e->a = two; read_user(e->text, 110, P(one)); return send(c, e, SMALL); }
    read_user_str(e->text, TEXT, P(one));
    if (form == 2) { read_user_str(e->text2, TEXT, P(two)); return send(c, e, sizeof *e); }
    e->a = two; return send(c, e, SMALL);
}

// Who an app talks to: the interface at the start of the message and the number of its method.
// Counted here, because an app sends thousands of them.
SEC("kprobe/binder_k") int binder_k(u64 *c) {
    u32 uid = uid_gid(); if (!map_lookup(&UIDS, &uid) || (u32)A4(c)) return 0;
    struct { u64 target, cookie; u32 code, flags, pid, euid; u64 size, offsets, buffer; } t = {};
    if (read_kernel(&t, sizeof t, P(A3(c)))) return 0;
    u32 h[5] = {}; if (read_user(h, sizeof h, P(t.buffer))) return 0;
    // In the stack: before 4.18 a key cannot be anywhere else.
    struct call k = {.uid = uid, .code = t.code};
    // The strict mode, who works for whom (since Android 10), a mark (since 11), and the name in UTF-16.
    u32 at = 12, n = h[2];
    if (h[1] > 0 && h[1] <= 200) { at = 8; n = h[1]; }
    else if (n > 200) { at = 16; n = h[3]; }
    if (n == 0 || n > 200) return 0;
    n *= 2; if (n > 127) n = 126;
    // Never 0, which old kernels refuse: one more, of the zero that ends the name.
    read_user(k.name, (n & 126) + 1, P(t.buffer + at)); k.name[126] = 0;
    u64 one = 1, *v = map_lookup(&BINDER, &k);
    if (v) __sync_fetch_and_add(v, 1); else map_update(&BINDER, &k, &one, 0);
    return 0;
}
char LICENSE[] SEC("license") = "GPL";
