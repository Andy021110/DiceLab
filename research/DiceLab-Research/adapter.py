"""Host-neutral driver for native function calls. The host supplies one model turn at a time."""
import json
from studio import RULES, TOOLS, invoke, valid_id

TASK = """你负责设计吹牛骰策略。可以自主选择实验、读取数据和改版。先读取研究账户及当前项目，成功验证后才可定稿。定稿后停止。一次只用一个工具，勿返回正文。场景和批次相同时可同牌对比。依据完整证据选出一个版本，避免只拟合某位陪练。"""

def loop(study, propose, max_turns=24):
    """propose(messages, tools) returns a single assistant message with tool_calls."""
    if type(max_turns) is not int or not 1 <= max_turns <= 100:
        raise ValueError('回合上限应在 1 至 100 之间')
    status=study.call('budget','get_budget',{})
    if status['final']:
        return {'turns':0,'final':status['final']}
    messages=[{'role':'user','content':TASK+'\n'+RULES+'\n剩余研究局数 '+str(status['available'])}]
    for step in range(1,max_turns+1):
        response=propose(messages, TOOLS)
        calls=response.get('tool_calls') or []
        if len(calls)!=1 or not valid_id(calls[0].get('id')):
            messages.append({'role':'user','content':'未执行。请仅发送一次带独立编号的原生工具调用。'})
            continue
        call=calls[0];fn=call.get('function',{})
        token=call['id']
        messages.append({'role':'assistant','content':'','tool_calls':calls})
        try:
            args=json.loads(fn.get('arguments',''))
        except (TypeError,ValueError):
            result={'ok':False,'error':'工具参数需要为合法 JSON'}
        else:
            result=invoke(study,dict(id=token,name=fn.get('name'),arguments=args))
        messages.append({'role':'tool','tool_call_id':token,
                         'content':json.dumps(result,ensure_ascii=False,separators=(',',':'))})
        if fn.get('name')=='finalize_strategy' and result['ok']:
            return {'turns':step,'final':result['value']}
    return {'turns':max_turns,'final':None}

