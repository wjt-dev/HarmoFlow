"""A text-only Codex subprocess with validated native design output."""
import json, re, subprocess, sys
from pathlib import Path
from .core import Problem, check, model, validate_design, design, encode, read
from agent import generate

def explain_empty(response):
    value=str(response.get('interface',''))
    if re.search('网络|联网|服务端|登录|云端|后端|数据库|文件|权限|多页|浏览器|网页',value):
        return '需求涉及联网、存储、账号、跨页或额外权限，超出了单页离线范围。请缩小需求后重试，原内容仍保留。'
    return '模型没有给出可执行的验收步骤。请补充初始状态、用户操作和预期变化，再重新生成。'

def plan(doc,out):
    spec=doc['spec']
    ui,checks=design(spec['name'],spec['request'],out,model(doc['model']))
    if not checks['steps']:
        raise Problem(explain_empty({'interface':ui}))
    spec['interface']=ui
    doc['checks']=checks
    validate_design(doc)
    return doc

def model_error(folder,err):
    if isinstance(err,Problem):
        return str(err)
    try:
        usage=read(folder/'usage.json')
    except (OSError,ValueError):
        usage={}
    detail=str(err)+' '+str(usage.get('errors',''))
    if isinstance(err,subprocess.TimeoutExpired) or re.search('timeout|timed out',detail,re.I):
        return '模型等待超时。已保留输入与上次结果，请检查连接后重试。'
    if re.search('not found|No such file',detail,re.I):
        return '本机未找到 Codex CLI。请先确认 codex.cmd 可用，再点重试。'
    if re.search('401|403|login|sign in|unauthorized|authenticat',detail,re.I):
        return 'Codex 登录失效或当前账户无权限。请在本机完成登录，再用原需求重试。'
    if re.search('429|rate.limit|quota|credits',detail,re.I):
        return '当前模型额度或请求频率已达限制。稍后重试或更换可用模型。'
    if re.search('model.+(not supported|not found|invalid|unknown|not available)',detail,re.I):
        return '本机账号不可使用此模型。请在模型与工具中切换可用模型。'
    if re.search('connection|unreachable|network|502|503|504|stream disconnected',detail,re.I):
        return '模型服务连接中断。请检查本机连接，已保留本次需求，可重新发起。'
    return '模型未返回可用结果。请查看任务记录，核对模型与单页离线范围后重试。'

def child():
    # The parent writes this pipe only after AssignProcessToJobObject succeeds.
    packet=json.loads(sys.stdin.buffer.read())
    action=packet['action']
    check(action in ('design','code'),'未知本地任务')
    folder=Path.cwd()/('planner' if action=='design' else 'writer')
    doc=packet['document']
    try:
        result={'doc':plan(doc,folder)} if action=='design' else {'source':generate(doc['spec'],folder,model(doc['model']))}
    except Exception as exc:
        result={'error':model_error(folder,exc)}
    sys.stdout.buffer.write(encode(result))
    sys.stdout.buffer.flush()
