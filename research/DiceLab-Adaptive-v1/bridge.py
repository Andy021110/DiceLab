"""Isolated participant. Load only the sibling judge before dropping privileges."""
import ast
import json
import math
import resource
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "DiceLab-Challenge"))
import worker as guard

HOOKS = {"initialize": 0, "begin_game": 2, "decide": 1, "update": 3}
STATE = 256 * 1024
ROUND = 8 * 1024


def check_value(value, depth=0):
    if depth > 20:
        raise ValueError("state_depth")
    t = type(value)
    if t is dict:
        for k, v in value.items():
            if type(k) is not str:
                raise ValueError("key_type")
            check_value(v, depth + 1)
    elif t is list:
        for v in value:
            check_value(v, depth + 1)
    elif t in (str, bool, type(None)):
        return
    elif t is int and value.bit_length() <= 256:
        return
    elif t is float and math.isfinite(value):
        return
    else:
        raise ValueError("state_type")


def emit(status, value=None):
    used = resource.getrusage(0).ru_maxrss
    if used > guard.LIMIT:
        status, value = "memory", None
    buf = json.dumps([status, value, used], ensure_ascii=False, allow_nan=False,
                     separators=(",", ":")).encode("utf-8")
    sys.stdout.buffer.write(buf + b"\n")
    sys.stdout.buffer.flush()
    if status == "memory":
        sys.exit(1)


def check_code(src):
    code = guard.validate(src)
    params = {fn.name: len(fn.args.args) for fn in ast.parse(src).body
              if isinstance(fn, ast.FunctionDef) and fn.name in HOOKS}
    if params == {"decide": 1}:
        return code, "static"
    if params != HOOKS:
        raise guard.Reject("incomplete_hooks")
    return code, "adaptive"


def main():
    guard.isolate()
    emit("isolated")
    try:
        src = json.loads(sys.stdin.buffer.readline(guard.CAP * 6 + 32))
        code, kind = check_code(src)
    except guard.Reject as e:
        emit("reject", str(e)[:64])
        return
    except Exception as e:
        emit("reject", type(e).__name__)
        return
    emit("ready", kind)
    for line in sys.stdin.buffer:
        scope = {"__builtins__": guard.PUBLIC.copy()}
        try:
            name, args = json.loads(line)
            if name not in HOOKS or (kind == "static" and name != "decide"):
                raise ValueError("hook")
            exec(code, scope)
            value = scope[name](*args)
            if name == "decide":
                if type(value) is not int or not 0 <= value <= 60:
                    raise ValueError("action_type_or_range")
            else:
                if type(value) is not dict:
                    raise ValueError("object_required")
                check_value(value)
                cap = ROUND if name == "begin_game" else STATE
                size = len(json.dumps(value, ensure_ascii=False, allow_nan=False,
                                      separators=(",", ":")).encode("utf-8"))
                if size > cap:
                    raise ValueError("state_size")
            emit("ok", value)
        except MemoryError:
            emit("memory")
            return
        except Exception as e:
            reason = str(e) if type(e) is ValueError and str(e) in {
                "state_size", "state_type", "state_depth", "key_type",
                "action_type_or_range", "object_required", "hook"} else type(e).__name__
            emit("error", reason)
        finally:
            scope.clear()


if __name__ == "__main__":
    main()
