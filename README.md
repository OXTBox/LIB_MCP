# LIB_MCP

A developer tool that lets an AI model or a terminal command run, check and snapshot xTalk code in a running xTalk IDE or app on your own PC.

<!-- PICTURE SLOT: a terminal running a compile check next to the small server window -->

**You need:** Windows. An xTalk IDE such as OXT-Beyond, or the included `standalone/xt3d_MCP.exe` (not signed: Windows will warn; choose "More info", then "Run anyway"). Python 3.8 or newer for the command line and MCP parts, with no extra packages. It runs any code it is sent, from this PC only and only with its token. Use it for development; never ship it inside something you give to others.

**Start it:**
1. In the IDE: `start using stack "<path>/LIB_MCP/livecode/lib_mcp.livecodescript"`
2. Then: `DevServer.Start 8766`
3. In a terminal, in the LIB_MCP folder (WSL): `tools/lcmcp ping`, then `tools/lcmcp run 'put the version'`

**Ask or report:** [Issues](https://github.com/OXTBox/LIB_MCP/issues) for bugs, [Discussions](https://github.com/orgs/OXTBox/discussions) for questions.

---

## More about this project

Lets Claude Code, a local model (LM Studio, through MCP) or any tool drive a running
LiveCode 9.6.3: run code, evaluate expressions, **compile-check scripts**, read script
errors (translated, from a log file), and take snapshots. Part of a family of separate
libraries; see "Family" below.

| Path | What it is |
|---|---|
| `livecode/lib_mcp.livecodescript` | The server: a LiveCode library stack (`start using`) |
| `standalone/xt3d_MCP.livecode` + `launcher.livecodescript` | A standalone build of the server (port 8767) that clients start by themselves |
| `python/lib_mcp/` | Python package, standard library only: `client`, `cli` (`lcmcp`), `mcp_server`, `ask_local`, `eval_livecode`, `livecode_primer.md` |
| `tools/lcmcp` | Runs the command line without installing anything |

## In LiveCode

```
start using stack "<path>/LIB_MCP/livecode/lib_mcp.livecodescript"
DevServer.Start 8766, "<stack that /run should talk to>"
```

Or open that file with File > Open Stack (starts on 8766). Everything it writes goes to
`C:\LIB_MCP`: token files, `livecode_errors.txt` (every script error, translated), and
LiveCode's error message lists (saved when it starts in the IDE, used by the standalone).

The target stack may define `DevServer.Exec pCode` and `DevServer.Eval pExpr` so `/run`
reaches its handlers and script locals; without them, code runs in the library.

## From a terminal (WSL or Windows)

```
tools/lcmcp ping                     # the IDE (8766)
tools/lcmcp --standalone ping        # the standalone (8767), started if needed
tools/lcmcp compile some.livecodescript
tools/lcmcp run 'put the version'
tools/lcmcp errors 3
tools/lcmcp harvest Stack.livecode   # stack file -> XTJSON folder (needs LIB_XTJSON beside this)
```

Or install the package: `pip install -e python/` gives `lcmcp`, `lcmcp-server`, `lcmcp-ask`.

## An installed Vibecode3D in LM Studio

`python/lib_mcp/vibecode3d_mcp.py` (Python 3, nothing else) turns the AI port of the Vibecode3D Library into tools: list, open, close, read, copy, change and
write games, their errors, a picture. In the Library: AI port, "Copy for LM Studio", and paste that into LM Studio's mcp.json; the steps stand there.
It reaches the Library (8771, or `--port N`) and the game that it opened (the next number). It writes only in the user's own games folder, saves only what
compiles, and keeps the script before. A 4B model that can use tools (spark-x2.6-4b) opened, copied, changed and wrote small games with it, 29 Dec 2026,
through LM Studio's local server.

## MCP (LM Studio, Claude Desktop)

`python/lib_mcp/mcp_server.py`, with tool packs from other libraries via `--tools pack.py`.
See the header of `mcp_server.py` for the LM Studio `mcp.json` entry. Packs so far:
`xt3D_Raylib_Livecode_Bridge/mcp/xt3d_tools.py` and `LIB_XTJSON/mcp/xtjson_tools.py`
(harvest a stack, then ask about its handlers, globals, custom properties and scripts).

Built-in tools: `livecode_primer`, `livecode_status`, `livecode_run`, `livecode_eval`,
`livecode_compile`, `livecode_errors`, `livecode_snapshot`. Small local models do not know
LiveCode; `livecode_primer.md` fixes that (tested with spark-x2.6-4b).

## The standalone

Paste `standalone/launcher.livecodescript` as the stack script of
`standalone/xt3d_MCP.livecode` and build for Windows. The build lands in
`standalone/xt3d_MCP/Windows x86-64/`. It finds `livecode/lib_mcp.livecodescript` by
walking up from its own file, so server changes need no rebuild.

**This runs any code it is sent.** It answers 127.0.0.1 only and checks a fresh token,
but it is for development: never put it inside an application you give to others.

## Family (separate libraries under ~/projects, each its own git repository)

| Library | What it is |
|---|---|
| `xt3D_Raylib_Livecode_Bridge` (xt3d) | raylib 3D for LiveCode (LCB extension + DLL); its MCP tool pack is `mcp/xt3d_tools.py` |
| `LIB_MCP` | this |
| `LIB_XTJSON` | stacks <-> JSON (harvest, rebuild, diff) |
| `LIB_BIT` | 1-bit grids: PBM text, BitFontMaker2 fonts, sprite frames |
| `LIB_TRACE` | bitmap outline tracing, grid to 3D map |
| `Vibecode3D` | the vector 3D engine (contains LIB_LLM) |
| `xtalk_py` | Python runtime for xTalk (planned) |

## Compile without a window (2026-11-15)
`python3 -I python/lib_mcp/compile_headless.py FILE...` compile-checks scripts with the LiveCode
9.6.3 **server** in WSL (`LIB_BIN/livecode-server/9.6.3-linux-x64`): no IDE, no standalone,
nothing on the owner's screen. COMPILES / ERRORS with the line and the word. It checks syntax
only; anything that needs the script to run still needs the IDE or the standalone.


## Licence

GPL-3.0 (see `LICENSE`), because the xTalk work here is built on the GPL-licensed LiveCode Community 9 engine. Copyright (c) 2026 xAction.

The Python files (`.py`) and other material that is not xTalk are also offered under the MIT licence, Copyright (c) 2026 xAction: you may use them under either licence.
