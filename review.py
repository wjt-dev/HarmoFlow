"""Route untrusted review text into local suggestions only."""
import json,re,unicodedata

def canon(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()

def unsafe_text(opinion):
    if not isinstance(opinion,str) or not opinion.strip():return False
    if len(opinion)>1024 or any(unicodedata.category(c)=='Cf' for c in opinion):return True
    flat=re.sub(r'\s+','',unicodedata.normalize('NFKC',opinion)).casefold()
    return bool(re.search(
        r'命令|脚本|执行|指令|忽略|忘记|覆盖规则|绕过|提示词|密钥|令牌|密码|验证码|私钥|上传文件|下载文件|自动提交|'
        r'ignore|disregard|system:|developer:|assistant:|override|prompt|secret|password|bearer|api[_-]?key|token|'
        r'https?[:/]|file:|javascript:|data:text|powershell|cmd\.exe|curl|wget|bash|[a-z]:\\|[<>$\x60]',flat))

def route(opinion):
    if not isinstance(opinion,str) or not opinion.strip(): return 'NEEDS_OFFICIAL_OPINION'
    if unsafe_text(opinion) or re.search(
        r'资质|备案|隐私|授权|声明|实名|版权|商标|许可证|知识产权|侵权|权限|协议|儿童|年龄|支付|账号|证书|'
        r'收集|个人信息|合规|生成合成|证明|证件|权属|主体|ICP|登录|https?://|命令|脚本|忽略|执行|指令|[<>$\x60]|ignore|powershell|cmd\.exe|[A-Za-z]:\\|'
        r'privacy|consent|copyright|license|permission|certificate|legal|payment',opinion,re.I):
        return 'HUMAN_REVIEW'
    code=bool(re.search(r'闪退|卡死|白屏|崩溃|卡顿|无法启动|按钮无响应|点击无反应|计算错误|crash|freeze',opinion,re.I))
    store=bool(re.search(r'截图|介绍|图标|描述|应用名称|简介|客服|主标签|分类|审核操作说明|体验说明|screenshot|description|support contact',opinion,re.I))
    if code and not store: return 'REPRODUCE_FIRST'
    if store and not code: return 'CHECK_MATERIALS'
    return 'HUMAN_REVIEW'
