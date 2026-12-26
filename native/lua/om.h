/* What Lua's own files are built with here: a line editor for its console, and Android's folders. */
#ifndef OM_LUA_H
#define OM_LUA_H

#include <stdlib.h>

char *linenoise(const char *prompt);
int linenoiseHistoryAdd(const char *line);
void om_console(void);
int om_tmpnam(char *buffer);

#define lua_initreadline(L) ((void)L, om_console())
#define lua_readline(L, b, p) ((void)L, ((b) = linenoise(p)) != NULL)
#define lua_saveline(L, line) ((void)L, linenoiseHistoryAdd(line))
#define lua_freeline(L, b) ((void)L, free(b))

#define LUA_TMPNAMBUFSIZE 512
#define lua_tmpnam(b, e) { e = !om_tmpnam(b); }

#endif
