/* The libraries that come with this Lua, and what Android has in other places. */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include "linenoise.h"
#include "om.h"

int luaopen_lfs(lua_State *L);
int luaopen_cjson(lua_State *L);
int luaopen_cjson_safe(lua_State *L);
int luaopen_lpeg(lua_State *L);

extern const char om_re[];
extern const size_t om_re_size;

static int open_re(lua_State *L) {
    if (luaL_loadbuffer(L, om_re, om_re_size, "=re") != LUA_OK) return lua_error(L);
    lua_call(L, 0, 1);
    return 1;
}

static const luaL_Reg libraries[] = {
    { "lfs", luaopen_lfs },
    { "cjson", luaopen_cjson },
    { "cjson.safe", luaopen_cjson_safe },
    { "lpeg", luaopen_lpeg },
    { "re", open_re },
    { NULL, NULL },
};

/* The standard ones, those above for require, and the modules of the script's folder and of ~/lua. */
void om_openlibs(lua_State *L) {
    luaL_openlibs(L);
    luaL_getsubtable(L, LUA_REGISTRYINDEX, LUA_PRELOAD_TABLE);
    luaL_setfuncs(L, libraries, 0);
    lua_pop(L, 1);
    const char *home = getenv("HOME");
    if (home != NULL && *home != '\0' && getenv("LUA_PATH") == NULL && getenv("LUA_PATH_5_4") == NULL) {
        lua_getglobal(L, LUA_LOADLIBNAME);
        lua_pushfstring(L, "./?.lua;./?/init.lua;%s/lua/?.lua;%s/lua/?/init.lua", home, home);
        lua_setfield(L, -2, "path");
        lua_pushliteral(L, "");
        lua_setfield(L, -2, "cpath");
        lua_pop(L, 1);
    }
}

static const char *temporary_folder(void) {
    const char *folders[] = { getenv("TMPDIR"), getenv("HOME"), "/data/local/tmp", "/tmp" };
    for (size_t i = 0; i < sizeof folders / sizeof *folders; i++)
        if (folders[i] != NULL && access(folders[i], W_OK) == 0) return folders[i];
    return ".";
}

int om_tmpnam(char *buffer) {
    int length = snprintf(buffer, LUA_TMPNAMBUFSIZE, "%s/lua_XXXXXX", temporary_folder());
    if (length < 0 || length >= LUA_TMPNAMBUFSIZE) return 0;
    int file = mkstemp(buffer);
    if (file == -1) return 0;
    close(file);
    return 1;
}

static char history[512];

static void save_history(void) { linenoiseHistorySave(history); }

void om_console(void) {
    const char *home = getenv("HOME");
    linenoiseSetMultiLine(1);
    if (home == NULL || *home == '\0' || snprintf(history, sizeof history, "%s/.lua_history", home) >= (int) sizeof history) return;
    linenoiseHistoryLoad(history);
    atexit(save_history);
}
