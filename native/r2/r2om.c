/* r2om: what OpenManager asks about a program or a library, answered as one line of JSON.
 * It uses the libraries of radare2 and the decompiler of r2ghidra. LGPL-3.0-or-later, as they are.
 *
 * What the person writes (a file, the name of a function) is never part of a command of radare2: names
 * are looked up in its tables, and the few commands used here are fixed and run at an address. The
 * addresses are 64-bit numbers here and "0x..." strings in the JSON, which has no such numbers. */
#define _GNU_SOURCE
#include <r_core.h>
#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdarg.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#define R2OM_VERSION "1.0.0"
/* The one of engine.sh. */
#define R2GHIDRA_VERSION "6.2.6"
#define SECONDS 1200
/* With more code than this, only what the symbols and the entry point lead to is analysed. */
#define MUCH_CODE (8 << 20)
#define INSTALLED "/root/.om-r2"

static FILE *out;

/* --- JSON ------------------------------------------------------------------------------------- */

/* The bytes of the UTF-8 character that starts there, or 0 if it is not one. */
static int utf8_length(const unsigned char *s) {
	int n = s[0] < 0x80? 1: s[0] >= 0xc2 && s[0] < 0xe0? 2: (s[0] & 0xf0) == 0xe0? 3: s[0] >= 0xf0 && s[0] < 0xf5? 4: 0;
	int i;
	/* The end of the string is not a continuation, so this never reads past it. */
	for (i = 1; i < n; i++) {
		if ((s[i] & 0xc0) != 0x80) {
			return 0;
		}
	}
	if ((s[0] == 0xe0 && s[1] < 0xa0) || (s[0] == 0xed && s[1] > 0x9f) || (s[0] == 0xf0 && s[1] < 0x90) || (s[0] == 0xf4 && s[1] > 0x8f)) {
		return 0;
	}
	return n;
}

static void json_string(const char *text) {
	const unsigned char *s = (const unsigned char *)(text? text: "");
	fputc ('"', out);
	while (*s) {
		int n = utf8_length (s);
		if (!n) {
			fputs ("\\ufffd", out);
			n = 1;
		} else if (*s == '"' || *s == '\\') {
			fprintf (out, "\\%c", *s);
		} else if (*s == '\n') {
			fputs ("\\n", out);
		} else if (*s == '\t') {
			fputs ("\\t", out);
		} else if (*s < 0x20 || *s == 0x7f) {
			fprintf (out, "\\u%04x", *s);
		} else {
			fwrite (s, 1, n, out);
		}
		s += n;
	}
	fputc ('"', out);
}

static void json_key(const char *before, const char *key, const char *value) {
	fprintf (out, "%s\"%s\":", before, key);
	json_string (value);
}

static void json_address(const char *before, const char *key, ut64 value) {
	fprintf (out, "%s\"%s\":\"0x%" PRIx64 "\"", before, key, (uint64_t)value);
}

static void json_number(const char *before, const char *key, ut64 value) {
	fprintf (out, "%s\"%s\":%" PRIu64, before, key, (uint64_t)value);
}

static void finish(int status) {
	/* Without freeing the analysis: it takes long, and the process ends here. */
	_exit (fflush (out) == 0? status: 1);
}

static __attribute__((noreturn, format(printf, 1, 2))) void fail(const char *format, ...) {
	char text[1024];
	va_list args;
	va_start (args, format);
	vsnprintf (text, sizeof (text), format, args);
	va_end (args);
	json_key ("{\"ok\":false,", "error", text);
	fputs ("}\n", out);
	finish (1);
	_exit (1);
}

/* --- The file ---------------------------------------------------------------------------------- */

/* Only its own plugin and folders: not the plugins, scripts and settings that the person may have for
 * radare2, nor what the environment says. */
static void isolate(void) {
	static const char *const unwanted[] = { "R2_ARGS", "R2_NOPLUGINS", "R2_LIBR_PLUGINS", "R2_MAGIC_PATH", "R2_RCFILE", "R2_LOG_FILE", "R2_DEBUG", "R2_CFG_OLDSHELL", "RABIN2_ARGS", NULL };
	char prefix[PATH_MAX], path[PATH_MAX + 32];
	int i;
	ssize_t n = readlink ("/proc/self/exe", prefix, sizeof (prefix) - 1);
	prefix[n > 0? n: 0] = 0;
	char *end = strstr (prefix, "/bin/r2om");
	if (end && !strcmp (end, "/bin/r2om")) {
		*end = 0;
	} else {
		strcpy (prefix, INSTALLED);
	}
	for (i = 0; unwanted[i]; i++) {
		unsetenv (unwanted[i]);
	}
	setenv ("R2_PREFIX", prefix, 1);
	snprintf (path, sizeof (path), "%s/sleigh", prefix);
	setenv ("SLEIGHHOME", path, 1);
	snprintf (path, sizeof (path), "%s/none", prefix);
	setenv ("HOME", path, 1);
	setenv ("XDG_DATA_HOME", path, 1);
	setenv ("XDG_CONFIG_HOME", path, 1);
	setenv ("XDG_CACHE_HOME", path, 1);
	setenv ("XDG_STATE_HOME", path, 1);
}

static RCore *open_file(const char *file) {
	struct stat info;
	/* From the root, so that it is always a path and never the address of a plugin (http://, exec://). */
	char *path = realpath (file, NULL);
	if (!path || stat (path, &info) || !S_ISREG (info.st_mode)) {
		fail ("There is no such file: %s", file);
	}
	if (access (path, R_OK)) {
		fail ("The file cannot be read: %s", file);
	}
	isolate ();
	RCore *core = r_core_new ();
	if (!core) {
		fail ("radare2 did not start");
	}
	RConfig *config = core->config;
	r_config_set_i (config, "scr.color", 0);
	r_config_set_b (config, "scr.interactive", false);
	r_config_set_b (config, "scr.prompt", false);
	r_config_set_b (config, "scr.utf8", false);
	r_config_set_b (config, "asm.lines", false);
	r_config_set_i (config, "bin.str.maxbuf", 512 << 20);
	r_core_loadlibs (core, R_CORE_LOADLIBS_ALL, NULL);
	if (!r_core_file_open (core, path, R_PERM_R, 0) || !r_core_bin_load (core, path, UT64_MAX)) {
		fail ("The file could not be opened: %s", file);
	}
	RBinInfo *bin = r_bin_get_info (core->bin);
	if (!bin || R_STR_ISEMPTY (bin->arch) || !r_bin_cur_object (core->bin)) {
		fail ("It is not a program or a library that can be read: %s", file);
	}
	free (path);
	return core;
}

static ut64 address_of(RCore *core, ut64 paddr, ut64 vaddr) {
	return r_bin_get_vaddr (core->bin, paddr, vaddr);
}

static const char *symbol_name(const RBinName *name) {
	return !name? "": R_STR_ISNOTEMPTY (name->oname)? name->oname: R_STR_ISNOTEMPTY (name->name)? name->name: "";
}

static ut64 code_size(RCore *core) {
	ut64 size = 0;
	RBinSection *section;
	RVecRBinSection *sections = r_bin_get_sections_vec (core->bin);
	if (sections) {
		R_VEC_FOREACH (sections, section) {
			if (!section->is_segment && (section->perm & R_PERM_X)) {
				size += section->size;
			}
		}
	}
	return size;
}

/* --- Calls through the PLT --------------------------------------------------------------------- */

/* A library calls its own exported functions like the ones of others: through a stub that jumps to the
 * address in a slot. Who asks for a function wants its real callers, and the stubs with its name. */
typedef struct {
	ut64 slot;
	ut64 stub;
	ut64 target;
	const char *name;
} Local;

static Local *locals;
static size_t local_count;

/* radare2 has it, and names with it the stubs of ARM64 and x86-64. */
R_API void r_core_anal_plt_stubs(RCore *core);

static int by_slot(const void *a, const void *b) {
	const Local *x = a, *y = b;
	return x->slot < y->slot? -1: x->slot > y->slot;
}

static bool is_plt(const RBinSection *section) {
	return section && section->name && !section->is_segment && (section->perm & R_PERM_X) && strstr (section->name, "plt");
}

static ut32 arm_immediate(ut32 word) {
	ut32 value = word & 0xff, turn = (word >> 7) & 30;
	return turn? (value >> turn) | (value << (32 - turn)): value;
}

/* The slot of the stub that starts there, or 0. */
static ut64 stub_slot(const ut8 *code, size_t size, ut64 addr, bool is_arm, ut64 got) {
	if (is_arm) {
		/* add ip, pc, A; add ip, ip, B; ldr pc, [ip, C]! */
		if (size < 12) {
			return 0;
		}
		ut32 a = r_read_le32 (code), b = r_read_le32 (code + 4), c = r_read_le32 (code + 8);
		if ((a & 0xfffff000) != 0xe28fc000 || (b & 0xfffff000) != 0xe28cc000 || (c & 0xfffff000) != 0xe5bcf000) {
			return 0;
		}
		return (ut32)(addr + 8 + arm_immediate (a) + arm_immediate (b) + (c & 0xfff));
	}
	/* endbr32, which is not always there; jmp [ebx + A] or jmp [A] */
	if (size >= 4 && r_read_le32 (code) == 0xfb1e0ff3) {
		code += 4;
		size -= 4;
	}
	if (size < 6 || code[0] != 0xff || (code[1] != 0xa3 && code[1] != 0x25)) {
		return 0;
	}
	return (ut32)(r_read_le32 (code + 2) + (code[1] == 0xa3? got: 0));
}

static void name_stubs(RCore *core) {
	RBinInfo *info = r_bin_get_info (core->bin);
	RVecRBinReloc *relocs = r_bin_get_relocs (core->bin);
	RVecRBinSection *sections = r_bin_get_sections_vec (core->bin);
	RBinSection *section;
	RBinReloc *reloc;
	bool is_arm = !strcmp (info->arch, "arm");
	ut64 got = 0;
	if (!relocs || !sections) {
		return;
	}
	locals = calloc (RVecRBinReloc_length (relocs) + 1, sizeof (Local));
	if (!locals) {
		fail ("There is not enough memory");
	}
	R_VEC_FOREACH (relocs, reloc) {
		const RBinSymbol *symbol = reloc->symbol;
		if (symbol && !symbol->is_imported && symbol->vaddr && *symbol_name (symbol->name)) {
			Local *local = &locals[local_count++];
			local->slot = address_of (core, reloc->paddr, reloc->vaddr);
			local->target = address_of (core, symbol->paddr, symbol->vaddr);
			local->name = symbol_name (symbol->name);
		}
	}
	qsort (locals, local_count, sizeof (Local), by_slot);
	r_core_anal_plt_stubs (core);
	if (info->bits == 64 || info->big_endian || (!is_arm && strcmp (info->arch, "x86"))) {
		return;
	}
	R_VEC_FOREACH (sections, section) {
		if (section->name && (!strcmp (section->name, ".got.plt") || (!got && !strcmp (section->name, ".got")))) {
			got = address_of (core, section->paddr, section->vaddr);
		}
	}
	R_VEC_FOREACH (sections, section) {
		if (!is_plt (section) || section->size > MUCH_CODE) {
			continue;
		}
		ut64 start = address_of (core, section->paddr, section->vaddr), at;
		ut8 *code = calloc (1, section->size + 1);
		if (code && r_io_read_at (core->io, start, code, (int)section->size)) {
			for (at = 0; at < section->size; at += 4) {
				Local wanted = { .slot = stub_slot (code + at, section->size - at, start + at, is_arm, got) };
				Local *local = wanted.slot? bsearch (&wanted, locals, local_count, sizeof (Local), by_slot): NULL;
				if (local && !local->stub) {
					char *name = r_str_newf ("sym.plt.%s", local->name);
					local->stub = start + at;
					r_flag_set (core->flags, name, local->stub, is_arm? 12: 6);
					free (name);
				}
			}
		}
		free (code);
	}
}

/* --- Functions --------------------------------------------------------------------------------- */

/* A library has no entry point, and radare2 calls entry0 its first function, which may have a name. */
static void name_entries(RCore *core) {
	RListIter *iter;
	RAnalFunction *function;
	RBinSymbol *symbol;
	RList *functions = r_anal_get_fcns (core->anal);
	RVecRBinSymbol *symbols = r_bin_get_symbols_vec (core->bin);
	if (!symbols) {
		return;
	}
	r_list_foreach (functions, iter, function) {
		if (!function->name || !r_str_startswith (function->name, "entry")) {
			continue;
		}
		R_VEC_FOREACH (symbols, symbol) {
			if (!symbol->is_imported && symbol->type && !strcmp (symbol->type, R_BIN_TYPE_FUNC_STR) && *symbol_name (symbol->name)
				&& address_of (core, symbol->paddr, symbol->vaddr) == function->addr) {
				char *name = r_str_newf ("sym.%s", symbol_name (symbol->name));
				r_anal_function_rename (function, name);
				free (name);
				break;
			}
		}
	}
}

static void analyse(RCore *core) {
	r_core_cmd0 (core, "aa");
	if (code_size (core) <= MUCH_CODE) {
		r_core_cmd0 (core, "aac");
	}
	name_entries (core);
}

static RAnalFunction *function_in(RCore *core, ut64 addr) {
	RAnalFunction *found = r_anal_get_function_at (core->anal, addr);
	if (!found) {
		RList *list = r_anal_get_functions_in (core->anal, addr);
		found = list? r_list_first (list): NULL;
		r_list_free (list);
	}
	return found;
}

/* Its function, or what is there. */
static const char *name_at(RCore *core, ut64 addr) {
	RAnalFunction *function = function_in (core, addr);
	if (function && function->name) {
		return function->name;
	}
	RFlagItem *flag = r_flag_get_at (core->flags, addr, false);
	return flag && flag->name? flag->name: "";
}

/* A number written whole, without anything after it. */
static bool read_number(const char *text, int base, ut64 *number) {
	char *end;
	if (!isxdigit ((unsigned char)*text)) {
		return false;
	}
	errno = 0;
	unsigned long long value = strtoull (text, &end, base);
	*number = value;
	return !errno && end != text && !*end;
}

static bool find_name(RCore *core, const char *name, ut64 *addr) {
	static const char *const prefixes[] = { "", "sym.", "sym.imp.", "imp.", NULL };
	static const char *const numbered[] = { "fcn.", "loc.", "sub.", NULL };
	RBinSymbol *symbol;
	int i;
	RVecRBinSymbol *symbols = r_bin_get_symbols_vec (core->bin);
	if (symbols) {
		R_VEC_FOREACH (symbols, symbol) {
			RBinName *names = symbol->name;
			if (names && !symbol->is_imported && symbol->vaddr && ((names->oname && !strcmp (names->oname, name)) || (names->name && !strcmp (names->name, name)))) {
				*addr = address_of (core, symbol->paddr, symbol->vaddr);
				return true;
			}
		}
	}
	for (i = 0; prefixes[i]; i++) {
		char *full = r_str_newf ("%s%s", prefixes[i], name);
		RFlagItem *flag = full? r_flag_get (core->flags, full): NULL;
		free (full);
		if (flag) {
			*addr = flag->addr;
			return true;
		}
	}
	RAnalFunction *function = r_anal_get_function_byname (core->anal, name);
	if (function) {
		*addr = function->addr;
		return true;
	}
	/* What radare2 calls the functions without a name: in another run they are not in its tables yet. */
	for (i = 0; numbered[i]; i++) {
		if (r_str_startswith (name, numbered[i]) && read_number (name + strlen (numbered[i]), 16, addr)) {
			return true;
		}
	}
	return false;
}

static ut64 find(RCore *core, const char *text) {
	ut64 addr = 0;
	bool is_hex = text[0] == '0' && (text[1] == 'x' || text[1] == 'X');
	if (is_hex || isdigit ((unsigned char)*text)) {
		if (!read_number (is_hex? text + 2: text, is_hex? 16: 10, &addr)) {
			fail ("It is not an address: %s", text);
		}
	} else if (!find_name (core, text, &addr)) {
		fail ("There is no function with that name: %s", text);
	}
	if (!r_io_is_valid_offset (core->io, addr, 0)) {
		fail ("That address is not in the file: 0x%" PRIx64, (uint64_t)addr);
	}
	return addr;
}

static RAnalFunction *function_at(RCore *core, ut64 *addr) {
	/* With the whole program known, the calls have names and arguments. */
	if (code_size (core) <= MUCH_CODE / 8) {
		analyse (core);
	}
	RAnalFunction *function = function_in (core, *addr);
	if (!function) {
		r_core_call_at (core, *addr, "af");
		name_entries (core);
		function = function_in (core, *addr);
	}
	if (function) {
		*addr = function->addr;
	}
	return function;
}

/* --- Commands ---------------------------------------------------------------------------------- */

typedef struct {
	const char *filter;
	ut64 limit;
	ut64 lines;
} Options;

typedef struct {
	const char *name;
	ut64 addr;
} Named;

static int by_name(const void *a, const void *b) {
	return strcmp (((const Named *)a)->name, ((const Named *)b)->name);
}

static int by_address(const void *a, const void *b) {
	const RAnalFunction *x = *(RAnalFunction *const *)a, *y = *(RAnalFunction *const *)b;
	return x->addr < y->addr? -1: x->addr > y->addr;
}

static bool passes(const Options *options, const char *text) {
	return !options->filter || (text && strcasestr (text, options->filter));
}

static void show_imports(RCore *core) {
	const char *before = "";
	size_t count = 0;
	RBinSymbol *symbol;
	RBinImport *import;
	RVecRBinSymbol *symbols = r_bin_get_symbols_vec (core->bin);
	RVecRBinImport *imports = r_bin_get_imports_vec (core->bin);
	/* Where the code calls each one. */
	Named *stubs = calloc (symbols? RVecRBinSymbol_length (symbols) + 1: 1, sizeof (Named));
	if (!stubs) {
		fail ("There is not enough memory");
	}
	if (symbols) {
		R_VEC_FOREACH (symbols, symbol) {
			if (symbol->is_imported && symbol->vaddr) {
				const char *name = symbol_name (symbol->name);
				stubs[count++] = (Named){ r_str_startswith (name, "imp.")? name + 4: name, address_of (core, symbol->paddr, symbol->vaddr) };
			}
		}
	}
	qsort (stubs, count, sizeof (Named), by_name);
	fputs (",\"imports\":[", out);
	if (imports) {
		R_VEC_FOREACH (imports, import) {
			Named wanted = { symbol_name (import->name), 0 };
			Named *stub = bsearch (&wanted, stubs, count, sizeof (Named), by_name);
			fputs (before, out);
			json_key ("{", "name", wanted.name);
			json_address (",", "plt", stub? stub->addr: 0);
			fputs ("}", out);
			before = ",";
		}
	}
	fputs ("]", out);
	free (stubs);
}

typedef struct {
	const char *name;
	ut64 addr;
	ut64 size;
	size_t order;
} Export;

static int by_export(const void *a, const void *b) {
	const Export *x = a, *y = b;
	int names = strcmp (x->name, y->name);
	return names? names: x->addr != y->addr? (x->addr < y->addr? -1: 1): x->order < y->order? -1: 1;
}

static int by_order(const void *a, const void *b) {
	return ((const Export *)a)->order < ((const Export *)b)->order? -1: 1;
}

/* Each one once: an ELF that is not stripped has them in two tables. */
static void show_exports(RCore *core) {
	size_t found = 0, count = 0, i;
	RBinSymbol *symbol;
	RVecRBinSymbol *symbols = r_bin_get_symbols_vec (core->bin);
	Export *exports = calloc (symbols? RVecRBinSymbol_length (symbols) + 1: 1, sizeof (Export));
	if (!exports) {
		fail ("There is not enough memory");
	}
	if (symbols) {
		R_VEC_FOREACH (symbols, symbol) {
			bool is_public = symbol->bind && (!strcmp (symbol->bind, R_BIN_BIND_GLOBAL_STR) || !strcmp (symbol->bind, R_BIN_BIND_WEAK_STR));
			if (!symbol->is_imported && is_public && *symbol_name (symbol->name)) {
				exports[found] = (Export){ symbol_name (symbol->name), address_of (core, symbol->paddr, symbol->vaddr), symbol->attr.size, found };
				found++;
			}
		}
	}
	qsort (exports, found, sizeof (Export), by_export);
	for (i = 0; i < found; i++) {
		if (!count || strcmp (exports[count - 1].name, exports[i].name) || exports[count - 1].addr != exports[i].addr) {
			exports[count++] = exports[i];
		}
	}
	qsort (exports, count, sizeof (Export), by_order);
	fputs (",\"exports\":[", out);
	for (i = 0; i < count; i++) {
		json_key (i? ",{": "{", "name", exports[i].name);
		json_address (",", "vaddr", exports[i].addr);
		json_number (",", "size", exports[i].size);
		fputs ("}", out);
	}
	fputs ("]", out);
	free (exports);
}

static void command_info(RCore *core, const char *file) {
	RBinInfo *info = r_bin_get_info (core->bin);
	const char *before = "";
	const char *kind = info->rclass? info->rclass: "";
	/* 16 is Thumb, the short instructions of a 32-bit ARM. */
	int bits = !strcmp (info->arch, "arm") && info->bits == 16? 32: info->bits;
	bool is_wide = !strcmp (kind, "elf") || !strcmp (kind, "pe") || !strcmp (kind, "mach0");
	char *format = is_wide? r_str_newf ("%s%d", kind, bits): strdup (kind);
	RBinSection *section;
	json_key ("{\"ok\":true,", "file", file);
	json_key (",", "arch", info->arch);
	json_number (",", "bits", bits);
	json_key (",", "format", format);
	json_key (",", "endian", info->big_endian? "big": "little");
	free (format);
	const RList *entries = r_bin_get_entries (core->bin);
	RBinAddr *entry = entries? r_list_first (entries): NULL;
	json_address (",", "entry", entry? address_of (core, entry->paddr, entry->vaddr): 0);
	fputs (",\"sections\":[", out);
	RVecRBinSection *sections = r_bin_get_sections_vec (core->bin);
	if (sections) {
		R_VEC_FOREACH (sections, section) {
			if (section->is_segment) {
				continue;
			}
			fputs (before, out);
			json_key ("{", "name", section->name);
			json_address (",", "vaddr", address_of (core, section->paddr, section->vaddr));
			json_number (",", "size", section->size? section->size: section->vsize);
			fprintf (out, ",\"perm\":\"%c%c%c\"}", section->perm & R_PERM_R? 'r': '-', section->perm & R_PERM_W? 'w': '-', section->perm & R_PERM_X? 'x': '-');
			before = ",";
		}
	}
	fputs ("]", out);
	show_imports (core);
	show_exports (core);
	fputs ("}\n", out);
}

static void command_functions(RCore *core, const Options *options) {
	RListIter *iter;
	RAnalFunction *function;
	size_t count = 0, i;
	analyse (core);
	RList *list = r_anal_get_fcns (core->anal);
	RAnalFunction **found = calloc (r_list_length (list) + 1, sizeof (*found));
	if (!found) {
		fail ("There is not enough memory");
	}
	r_list_foreach (list, iter, function) {
		if (passes (options, function->name)) {
			found[count++] = function;
		}
	}
	qsort (found, count, sizeof (*found), by_address);
	json_number ("{\"ok\":true,", "total", count);
	fputs (",\"functions\":[", out);
	for (i = 0; i < count && i < options->limit; i++) {
		json_key (i? ",{": "{", "name", found[i]->name);
		json_address (",", "addr", found[i]->addr);
		json_number (",", "size", r_anal_function_realsize (found[i]));
		fputs ("}", out);
	}
	fputs ("]}\n", out);
	free (found);
}

static void command_strings(RCore *core, const Options *options) {
	RBinString *string;
	ut64 total = 0, shown = 0;
	RBinObject *object = r_bin_cur_object (core->bin);
	RVecRBinString *strings = r_bin_get_strings (core->bin);
	if (strings) {
		R_VEC_FOREACH (strings, string) {
			total += passes (options, string->string);
		}
	}
	json_number ("{\"ok\":true,", "total", total);
	fputs (",\"strings\":[", out);
	if (strings) {
		R_VEC_FOREACH (strings, string) {
			if (shown >= options->limit) {
				break;
			}
			if (!passes (options, string->string)) {
				continue;
			}
			RBinSection *section = r_bin_get_section_at (object, string->paddr, false);
			json_address (shown++? ",{": "{", "vaddr", address_of (core, string->paddr, string->vaddr));
			json_address (",", "paddr", string->paddr);
			json_key (",", "section", section? section->name: "");
			json_key (",", "string", string->string);
			fputs ("}", out);
		}
	}
	fputs ("]}\n", out);
}

static void show_text(RCore *core, ut64 addr, const char *key, const char *text) {
	text += strspn (text, "\n");
	json_address ("{\"ok\":true,", "addr", addr);
	json_key (",", "name", name_at (core, addr));
	json_key (",", key, text);
	fputs ("}\n", out);
}

static void command_disasm(RCore *core, const char *where, const Options *options) {
	ut64 addr = find (core, where), start = addr;
	RAnalFunction *function = function_at (core, &start);
	char *text;
	if (function && !options->lines) {
		addr = start;
		text = r_core_cmd_str_at (core, addr, "pdr");
	} else {
		text = r_core_cmd_strf_at (core, addr, "pd %d", (int)(options->lines? options->lines: 64));
	}
	if (R_STR_ISEMPTY (text)) {
		fail ("There is no code at 0x%" PRIx64, (uint64_t)addr);
	}
	show_text (core, addr, "asm", text);
}

static void command_decompile(RCore *core, const char *where) {
	ut64 addr = find (core, where);
	if (!function_at (core, &addr)) {
		fail ("There is no function at 0x%" PRIx64, (uint64_t)addr);
	}
	char *text = r_core_cmd_str_at (core, addr, "pdgj");
	RJson *json = text? r_json_parse (text): NULL;
	const char *code = json && json->type == R_JSON_OBJECT? r_json_get_str (json, "code"): NULL;
	if (R_STR_ISEMPTY (code)) {
		const RJson *errors = json && json->type == R_JSON_OBJECT? r_json_get (json, "errors"): NULL;
		const RJson *error = errors && errors->type == R_JSON_ARRAY? r_json_item (errors, 0): NULL;
		fail ("The function could not be decompiled%s%s", error && error->type == R_JSON_STRING? ": ": "", error && error->type == R_JSON_STRING? error->str_value: "");
	}
	show_text (core, addr, "c", code);
}

static const char *reference_type(int type) {
	switch (type & 0xff) {
	case R_ANAL_REF_TYPE_CODE: return "code";
	case R_ANAL_REF_TYPE_CALL: return "call";
	case R_ANAL_REF_TYPE_JUMP: return "jump";
	case R_ANAL_REF_TYPE_DATA: return "data";
	case R_ANAL_REF_TYPE_ICOD: return "indirect";
	case R_ANAL_REF_TYPE_STRN: return "string";
	default: return "unknown";
	}
}

/* What a call to that address ends up in. */
static ut64 without_stub(ut64 addr) {
	size_t i;
	for (i = 0; i < local_count; i++) {
		if (locals[i].stub == addr) {
			return locals[i].target;
		}
	}
	return addr;
}

static const char *show_references(RCore *core, const char *before, const char *key, RVecAnalRef *references) {
	RAnalRef *reference;
	if (references) {
		R_VEC_FOREACH (references, reference) {
			ut64 addr = without_stub (reference->addr);
			json_address (before, key, addr);
			json_key (",", "func", name_at (core, addr));
			json_key (",", "type", reference_type (reference->type));
			fputs ("}", out);
			before = ",{";
		}
		RVecAnalRef_free (references);
	}
	return before;
}

/* The stubs that name_stubs did not find: the code in the PLT that reads the slot. */
static void find_stubs(RCore *core) {
	RAnalRef *reference;
	size_t i;
	RBinObject *object = r_bin_cur_object (core->bin);
	for (i = 0; i < local_count; i++) {
		RVecAnalRef *references = locals[i].stub? NULL: r_anal_xrefs_get (core->anal, locals[i].slot);
		if (!references) {
			continue;
		}
		R_VEC_FOREACH (references, reference) {
			if (is_plt (r_bin_get_section_at (object, reference->addr, true))) {
				RFlagItem *flag = r_flag_get_at (core->flags, reference->addr, true);
				RAnalFunction *function = function_in (core, reference->addr);
				bool is_named = flag && flag->name && r_str_startswith (flag->name, "sym.plt.");
				locals[i].stub = is_named? flag->addr: function? function->addr: reference->addr;
				break;
			}
		}
		RVecAnalRef_free (references);
	}
}

static void command_xrefs(RCore *core, const char *where) {
	ut64 addr = find (core, where);
	size_t i;
	analyse (core);
	/* Every instruction of the program: also the references from code that is not in a function. */
	r_core_cmd0 (core, "aar");
	find_stubs (core);
	RAnalFunction *function = r_anal_get_function_at (core->anal, addr);
	json_address ("{\"ok\":true,", "addr", addr);
	fputs (",\"to\":[", out);
	const char *before = show_references (core, "{", "from", r_anal_xrefs_get (core->anal, addr));
	for (i = 0; i < local_count; i++) {
		if (locals[i].target == addr && locals[i].stub) {
			before = show_references (core, before, "from", r_anal_xrefs_get (core->anal, locals[i].stub));
		}
	}
	fputs ("],\"from\":[", out);
	show_references (core, "{", "to", function? r_anal_function_get_refs (function): r_anal_refs_get (core->anal, addr));
	fputs ("]}\n", out);
}

/* --- Start ------------------------------------------------------------------------------------- */

static ut64 option_number(const char *name, const char *text, ut64 most) {
	ut64 value = 0;
	if (!text || !read_number (text, 10, &value) || !value || value > most) {
		fail ("%s needs a number from 1 to %" PRIu64, name, (uint64_t)most);
	}
	return value;
}

static void run(int argc, char **argv) {
	static const char *const commands[] = { "info", "functions", "strings", "disasm", "decompile", "xrefs", NULL };
	const char *values[3] = { NULL, NULL, NULL };
	Options options = { NULL, UT64_MAX, 0 };
	int count = 0, command, i;
	for (i = 1; i < argc; i++) {
		const char *next = i + 1 < argc? argv[i + 1]: NULL;
		if (!strcmp (argv[i], "--filter")) {
			if (!next) {
				fail ("--filter needs a text");
			}
			options.filter = *next? next: NULL;
			i++;
		} else if (!strcmp (argv[i], "--limit")) {
			options.limit = option_number ("--limit", next, UT32_MAX);
			i++;
		} else if (!strcmp (argv[i], "--lines")) {
			options.lines = option_number ("--lines", next, 100000);
			i++;
		} else if (count < 3) {
			values[count++] = argv[i];
		} else {
			fail ("Too many arguments: %s", argv[i]);
		}
	}
	for (command = 0; count && commands[command] && strcmp (commands[command], values[0]); command++) {
		;
	}
	if (!count || !commands[command]) {
		fail ("Usage: r2om info|functions|strings FILE [--filter TEXT] [--limit N], r2om disasm|decompile|xrefs FILE ADDRESS_OR_NAME [--lines N]");
	}
	if (count != (command < 3? 2: 3) || !*values[count - 1]) {
		fail ("%s needs a file%s", values[0], command < 3? "": " and the address or the name of a function");
	}
	RCore *core = open_file (values[1]);
	name_stubs (core);
	switch (command) {
	case 0: command_info (core, values[1]); break;
	case 1: command_functions (core, &options); break;
	case 2: command_strings (core, &options); break;
	case 3: command_disasm (core, values[2], &options); break;
	case 4: command_decompile (core, values[2]); break;
	case 5: command_xrefs (core, values[2]); break;
	}
}

/* The files come from anywhere, and a broken one can bring the analysis down: it runs in another
 * process, and the answer is JSON in any case. */
int main(int argc, char **argv) {
	int channel[2], status = 0;
	char *answer = NULL;
	size_t size = 0;
	if (argc == 2 && !strcmp (argv[1], "--version")) {
		puts ("r2om " R2OM_VERSION " (radare2 " R2_VERSION " + r2ghidra " R2GHIDRA_VERSION ")");
		return 0;
	}
	if (pipe (channel)) {
		perror ("r2om");
		return 1;
	}
	pid_t child = fork ();
	if (child < 0) {
		perror ("r2om");
		return 1;
	}
	if (!child) {
		struct rlimit none = { 0, 0 };
		int nowhere = open ("/dev/null", O_RDWR);
		setrlimit (RLIMIT_CORE, &none);
		close (channel[0]);
		out = fdopen (channel[1], "w");
		if (!out || nowhere < 0) {
			_exit (1);
		}
		fcntl (channel[1], F_SETFD, FD_CLOEXEC);
		/* What radare2 prints by itself is not part of the answer. */
		dup2 (nowhere, 0);
		dup2 (getenv ("R2OM_DEBUG")? 2: nowhere, 1);
		if (!getenv ("R2OM_DEBUG")) {
			dup2 (nowhere, 2);
		}
		alarm (SECONDS);
		run (argc, argv);
		finish (0);
	}
	close (channel[1]);
	out = open_memstream (&answer, &size);
	FILE *in = fdopen (channel[0], "r");
	if (!out || !in) {
		perror ("r2om");
		return 1;
	}
	char block[65536];
	size_t n;
	while ((n = fread (block, 1, sizeof (block), in)) > 0) {
		fwrite (block, 1, n, out);
	}
	fflush (out);
	while (waitpid (child, &status, 0) < 0 && errno == EINTR) {
		;
	}
	if (WIFEXITED (status) && size && answer[size - 1] == '\n') {
		return fwrite (answer, 1, size, stdout) == size && !fflush (stdout)? WEXITSTATUS (status): 1;
	}
	if (WIFSIGNALED (status) && WTERMSIG (status) == SIGALRM) {
		puts ("{\"ok\":false,\"error\":\"The analysis took too long\"}");
	} else {
		printf ("{\"ok\":false,\"error\":\"The analysis stopped: the file may be damaged, or there is not enough memory (%d)\"}\n", WIFSIGNALED (status)? WTERMSIG (status): WEXITSTATUS (status));
	}
	return 1;
}
