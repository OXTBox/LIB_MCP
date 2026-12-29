#!/usr/bin/env python3
"""LIB_MCP's checks that run without LiveCode (A-50: one test that runs): the script linter and
the WSL -> Windows path helper. The server routes need a running LiveCode and are not tested here.

    python3 -I tests/run_tests.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'python'))
from lib_mcp import lint                      # noqa: E402
from lib_mcp.client import local_to_win       # noqa: E402

CHECKS, FAILS = [0], []


def check(name, ok, got=None):
    CHECKS[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL  %s%s" % (name, "" if got is None else "  (got %r)" % (got,)))
    else:
        print("ok    %s" % name)


def done():
    print("\n%d of %d passed" % (CHECKS[0] - len(FAILS), CHECKS[0]))
    return 1 if FAILS else 0


def kinds(text):
    return [k for _, _, k, _ in lint.lint_text(text)]


def vibecode3d_tools():
    """the tools for an installed Vibecode3D, with a stand-in for the Library: names, what is refused, what is written"""
    import json
    import tempfile
    from lib_mcp import vibecode3d_mcp as v
    from lib_mcp.mcp_server import call_tool
    with tempfile.TemporaryDirectory() as root:
        mine, lib = os.path.join(root, 'mine'), os.path.join(root, 'lib')
        for folder, name in ((mine + '/MyGame', 'My Game'), (lib + '/common/Simple Test1', 'Simple Test1')):
            os.makedirs(folder)
            v.write_text(folder + '/game.txt', 'name\t%s\nscript\tVibecode3D_Play_X.livecodescript\n' % name)
            v.write_text(folder + '/Vibecode3D_Play_X.livecodescript', 'on Game.OnStart\n  put "cyan" into x\nend Game.OnStart\n')
        says = {'VL.MineFolder()': mine, 'VL.Libraries()': lib}
        keep = v.library, v.opened
        v.library = lambda route, body=None, **k: (says.get(body, '') if route == '/eval'
                                                   else 'COMPILE ERROR' if 'BAD' in body else 'COMPILES OK')
        v.opened = lambda: None

        def tool(name, **a):
            content, err = call_tool(v.TOOLS, name, a['a'])
            return err, content[0]['text']
        shipped = lib + '/common/Simple Test1/Vibecode3D_Play_X.livecodescript'
        before = v.read_text(shipped)
        check('tools: simpletest1 is Simple Test1', not tool('read_game', a={'name': 'simpletest1'})[0])
        check('tools: a shipped game is not changed',
              tool('change_game', a={'name': 'simpletest1', 'old_text': 'cyan', 'new_text': 'red'})[0]
              and tool('write_game', a={'name': 'Simple Test1', 'script': before})[0] and v.read_text(shipped) == before)
        check('tools: copy, then change', not tool('copy_game', a={'name': 'simpletest1', 'new_name': 'Red "Cube"'})[0]
              and not tool('change_game', a={'name': 'red cube', 'old_text': 'cyan', 'new_text': 'red'})[0]
              and '"red"' in v.read_text(mine + '/RedCube/Vibecode3D_Play_RedCube.livecodescript'))
        check('tools: the script before is kept', any(n.startswith('before_') for n in os.listdir(mine + '/RedCube')))
        own = mine + '/MyGame/Vibecode3D_Play_X.livecodescript'
        now = v.read_text(own)
        check('tools: what does not compile is not saved',
              tool('change_game', a={'name': 'my game', 'old_text': 'cyan', 'new_text': 'BAD'})[0] and v.read_text(own) == now)
        check('tools: old_text must be there once', tool('change_game', a={'name': 'my game', 'old_text': 'Game', 'new_text': 'x'})[0])
        tool('write_game', a={'name': '../../evil', 'script': 'on Game.OnStart\nend Game.OnStart'})
        check('tools: a name never leaves the games folder', sorted(os.listdir(mine)) == ['MyGame', 'RedCube', 'evil']
              and sorted(os.listdir(root)) == ['lib', 'mine'])
        # what Qwen3 4B did on the owner's laptop, 29 Dec 2026: 160 rings, no rings, no parts at all, a mesh with another name
        game = ('constant kCubeSize = 160 -- edge\non Game.OnStart\n  Mesh.Define "Cube.Box", Mesh.Box(kCubeSize, kCubeSize, kCubeSize)\n'
                '  put Entity.Spawn("Cube.Box", 0, 0, 600, "cyan") into sKey\nend Game.OnStart')
        tool('write_game', a={'name': 'Qwen', 'script': game})
        box, sphere = 'Mesh.Define "Cube.Box", Mesh.Box(kCubeSize, kCubeSize, kCubeSize)', 'Mesh.Define "Ball", Mesh.Sphere(%s)'
        for parts in ('kCubeSize, kCubeSize, kCubeSize', 'kCubeSize / 2', ''):
            err, said = tool('change_game', a={'name': 'qwen', 'old_text': box, 'new_text': sphere % parts})
            check('tools: Mesh.Sphere(%s) is refused, with what it needs' % parts, err and 'radius, rings, sides' in said, said)
        err, said = tool('change_game', a={'name': 'qwen', 'old_text': box, 'new_text': sphere % 'kCubeSize / 2, 8, 12'})
        check('tools: a mesh that nothing spawns is said', not err and '"Cube.Box"' in said, said)
        err, said = tool('change_game', a={'name': 'qwen', 'old_text': 'Spawn("Cube.Box"', 'new_text': 'Spawn("Ball"'})
        check('tools: ...and then it is right', not err and 'BUT' not in said, said)
        check('tools: the entry for LM Studio is JSON', 'vibecode3d' in json.loads('{%s}' % v.setup_entry()))
        v.library, v.opened = keep


def main():
    vibecode3d_tools()
    check('a clean handler has no problems', kinds('on mouseUp\n  put 1 into x\nend mouseUp\n') == [])
    check('empty-put: a put with no into', 'empty-put' in kinds('on mouseUp\n  put x\nend mouseUp\n'))
    check('a put into a variable is not empty-put', 'empty-put' not in kinds('on m\n  put "into" into x\nend m\n'))
    check('if-else: else after a one-line if', 'if-else' in kinds('on m\n  if x then put 1 into y\n  else\n    put 2 into y\n  end if\nend m\n'))
    check('step-repeat', 'step-repeat' in kinds('on m\n  repeat with i = 1 to 8 step 4\n  end repeat\nend m\n'))
    check('keyword-name: tText reads as text', 'keyword-name' in kinds('on m\n  put 1 into tExt\nend m\n'))
    check('-- lint-ok silences a line', kinds('on m\n  put x -- lint-ok\nend m\n') == [])
    check('/mnt/c path to C:', local_to_win('/mnt/c/LIB_MCP/x.txt') == 'C:/LIB_MCP/x.txt', local_to_win('/mnt/c/LIB_MCP/x.txt'))
    # headless compile (the LiveCode server in WSL, no window), when the server is installed
    from lib_mcp import compile_headless as ch
    import tempfile
    if os.path.exists(ch.SERVER):
        with tempfile.TemporaryDirectory() as d:
            good, bad = os.path.join(d, 'good.livecodescript'), os.path.join(d, 'bad.livecodescript')
            open(good, 'w').write('script "good"\non mouseUp\n   put 1 into x\nend mouseUp\n')
            open(bad, 'w').write('on mouseUp\n   put 1 into x\n   put 2 intoo y\nend mouseUp\n')
            res = dict(ch.check([good, bad]))
            check('headless compile: a good script compiles (the "script" header line skipped)', res[good] is None, res[good])
            check('headless compile: an error is found on its line', res[bad] and res[bad][0] == 3, res[bad])
    else:
        print('skip  headless compile (no LiveCode server in LIB_BIN)')
    return done()


if __name__ == '__main__':
    sys.exit(main())
