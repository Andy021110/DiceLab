"""Local macOS runner. Start with -ISB. Do not import a submission into the judge."""
import ast
import ctypes
import errno
import json
import math
import os
import resource
import socket
import sys

LIMIT = 128 * 1024 * 1024
CAP = 65536
CALLS = ('abs all any bool dict divmod enumerate float int len list max min ord '
         'range reversed round sorted str sum tuple zip').split()
METHODS = set('get items keys values index count append pop copy sort reverse join'.split())
MATH = set('comb perm factorial log log2 log10 sqrt exp ceil floor isfinite prod pi e'.split())
NODES = tuple(getattr(ast,k) for k in (
    'Module FunctionDef arguments arg Return Expr If IfExp For While Break Continue Pass '
    'Assign AugAssign Name Store Load Constant Dict List Tuple Subscript Slice '
    'comprehension GeneratorExp ListComp DictComp Call Attribute keyword '
    'Compare Eq NotEq Lt LtE Gt GtE In NotIn Is IsNot And Or BoolOp UnaryOp '
    'UAdd USub Not BinOp Add Sub Mult Div FloorDiv Mod Pow').split())

class Reject(ValueError):
    pass

def isolate():
    if sys.platform!='darwin' or not sys.flags.isolated or not sys.flags.no_site:
        raise RuntimeError('unsupported runtime')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    # Enter the local, irreversible deny-by-default profile before receiving code.
    lib=ctypes.CDLL('/usr/lib/libsandbox.dylib')
    lib.sandbox_init.argtypes=(ctypes.c_char_p,ctypes.c_uint64,ctypes.POINTER(ctypes.c_char_p))
    lib.sandbox_init.restype=ctypes.c_int
    err=ctypes.c_char_p()
    if lib.sandbox_init(b'(version 1)(deny default)',0,ctypes.byref(err))!=0:
        raise RuntimeError('sandbox failed')
    try:
        fd=os.open('/dev/null',os.O_RDONLY)
    except PermissionError:
        pass
    else:
        os.close(fd)
        raise RuntimeError('file access probe failed')
    try:
        with socket.socket() as test:
            if test.connect_ex(('127.0.0.1',0)) not in (errno.EPERM,errno.EACCES):
                raise RuntimeError('network probe failed')
    except PermissionError:
        pass

def validate(text):
    if len(text.encode('utf8'))>CAP:
        raise Reject('size')
    t=ast.parse(text,filename='<strategy>')
    if ast.get_docstring(t,clean=False) is not None:
        t.body.pop(0)
    if not all(isinstance(n,ast.FunctionDef) for n in t.body):
        raise Reject('top_level_functions_only')
    funcs=[n.name for n in t.body]
    if len(funcs)!=len(set(funcs)) or 'decide' not in funcs:
        raise Reject('need_one_decide')
    allowed=set(CALLS).union(funcs)
    nodes=list(ast.walk(t))
    if len(nodes)>10000: raise Reject('complexity')
    for n in nodes:
        if not isinstance(n,NODES):
            raise Reject('forbidden_'+type(n).__name__)
        if isinstance(n,ast.FunctionDef):
            args=n.args
            if n not in t.body or n.name.startswith('_') or n.name in CALLS or n.name=='math':
                raise Reject('helper_name')
            if (n.decorator_list or args.defaults or args.kwonlyargs or args.posonlyargs or
                args.vararg or args.kwarg or getattr(n,'type_params',None)):
                raise Reject('signature')
            if n.name=='decide' and len(args.args)!=1: raise Reject('decide_signature')
            for a in args.args:
                if a.arg.startswith('_'): raise Reject('private_name')
                a.annotation=None
            n.returns=None
        if isinstance(n,ast.Name) and n.id.startswith('_'): raise Reject('private_name')
        if isinstance(n,ast.Attribute):
            if not isinstance(n.ctx,ast.Load): raise Reject('attribute_write')
            if isinstance(n.value,ast.Name) and n.value.id=='math':
                if n.attr not in MATH: raise Reject('math_attribute')
            elif n.attr not in METHODS: raise Reject('attribute')
        if isinstance(n,ast.Call):
            if isinstance(n.func,ast.Name):
                if n.func.id not in allowed: raise Reject('call_'+n.func.id[:30])
            elif not isinstance(n.func,ast.Attribute): raise Reject('call_form')
        if isinstance(n,ast.Constant):
            if type(n.value) not in (int,float,str,bool,type(None)): raise Reject('literal')
            if type(n.value)==int and n.value.bit_length()>256: raise Reject('integer')
        if isinstance(n,ast.comprehension) and n.is_async: raise Reject('async')
    # Avoid single-operation, oversized allocations from common expressions.
    class Limits(ast.NodeTransformer):
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if isinstance(node.op,(ast.Mult,ast.Pow,ast.Mod)):
                f={ast.Mult:'_mul',ast.Pow:'_pow',ast.Mod:'_mod'}[type(node.op)]
                return ast.copy_location(ast.Call(ast.Name(f,ast.Load()),[node.left,node.right],[]),node)
            return node
        def visit_AugAssign(self,node):
            if isinstance(node.op,(ast.Mult,ast.Pow,ast.Mod)):
                if not isinstance(node.target,ast.Name): raise Reject('complex_augassign')
                rhs=ast.BinOp(ast.Name(node.target.id,ast.Load()),node.op,node.value)
                return self.visit(ast.copy_location(ast.Assign([node.target],rhs),node))
            return self.generic_visit(node)
    return compile(ast.fix_missing_locations(Limits().visit(t)),'<strategy>','exec',dont_inherit=True)

def mul(a,b):
    for x,y in ((a,b),(b,a)):
        if isinstance(x,(str,tuple,list)) and isinstance(y,int) and len(x)*y>100000:
            raise MemoryError()
    if type(a)==int and type(b)==int and a.bit_length()+b.bit_length()>32768:
        raise MemoryError()
    return a*b
def power(a,b):
    if abs(b)>1024 or type(a)==int and a.bit_length()*abs(b)>32768:
        raise MemoryError()
    return a**b
def modulo(a,b):
    if isinstance(a,str): raise ValueError()
    return a%b
def small_range(*args):
    v=range(*args)
    if len(v)>100000: raise MemoryError()
    return v

class Math:
    pass
def bounded(f):
    def safe(*xs):
        if not xs or abs(xs[0])>1000: raise MemoryError()
        return f(*xs)
    return safe
for name in MATH:
    item=getattr(math,name)
    setattr(Math,name, bounded(item) if name in ('factorial','comb','perm') else item)
PUBLIC={k:getattr(sys.modules['builtins'],k) for k in CALLS}
PUBLIC.update(range=small_range,math=Math,_mul=mul,_pow=power,_mod=modulo)

def reply(status,value=None):
    sys.stdout.write(json.dumps([status,value,resource.getrusage(0).ru_maxrss],separators=(',',':'))+'\n')
    sys.stdout.flush()

def main():
    try: isolate()
    except Exception:
        reply('isolation_unavailable')
        return
    reply('isolated')
    try:
        text=json.loads(sys.stdin.buffer.readline(6*CAP+32))
        code=validate(text)
    except Reject as e:
        reply('reject',str(e)[:80]);return
    except Exception as e:
        reply('reject',type(e).__name__);return
    reply('ready')
    for line in sys.stdin.buffer:
        try:
            obs=json.loads(line)
            scope={'__builtins__':PUBLIC.copy()}
            exec(code,scope)
            a=scope['decide'](obs)
            scope.clear()
            if resource.getrusage(0).ru_maxrss>LIMIT: reply('memory');return
            if type(a) is not int: reply('bad_type')
            elif not 0<=a<=60: reply('illegal')
            else: reply('ok',a)
        except MemoryError:
            reply('memory');return
        except Exception as e:
            reply('runtime',type(e).__name__[:40])

if __name__=='__main__':
    main()
