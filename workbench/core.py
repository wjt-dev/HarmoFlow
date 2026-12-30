"""Immutable engine pinning, validation, public projections and application identity."""
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import time
import uuid
import zipfile

APP = Path(sys.argv[0]).resolve()
PACKED = APP.suffix.lower() == '.pyz'
ROOT = APP.parent if PACKED else Path(__file__).resolve().parents[1]
PY = Path(sys.executable)
if PY.name.lower() == 'pythonw.exe':
    PY = PY.with_name('python.exe')

def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def hashed(value):
    return digest(encode(value))

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds')

def asset(name):
    if PACKED:
        with zipfile.ZipFile(APP) as z:
            return z.read('workbench/' + name)
    return (ROOT / 'workbench' / name).read_bytes()

class Problem(Exception):
    def __init__(self, message, code=409, *, field=None):
        self.field = field
        self.code = code
        super().__init__(message)

def check(value, message, code=409):
    if not value:
        raise Problem(message, code)

def text(value, title, minimum=1, maximum=2000, pattern=None):
    check(isinstance(value, str), title + '的类型不正确', 400)
    value = value.strip()
    check(minimum <= len(value) <= maximum and not re.search(r'[\x00-\x08\x0b-\x1f\x7f]', value)
          and (not pattern or re.fullmatch(pattern, value)), title + '的长度或格式不正确', 400)
    return value

def verify_file(path, expected):
    check(path.is_file() and not path.is_symlink() and digest(path.read_bytes()) == expected,
          '文件缺失或校验失败，已暂停使用 ' + path.name)

NATIVE = APP
START_HASH = digest(APP.read_bytes()) if PACKED else None
def check_engines():
    check(PACKED, '请从构建后的 HarmoFlow.pyz 启动服务。')
    verify_file(APP,START_HASH)

from agent import read, save, design
from flow import contract, mutex
from .protection import protect
from release_guard import local, assets

def seal(value):
    blob = protect(encode(value))
    check(unseal(blob) == value, 'Windows 加密回读失败')
    return blob

def unseal(blob):
    return json.loads(protect(bytes(blob), False))

def new_id():
    return uuid.uuid4().hex

def pid(bundle):
    return digest(bundle.encode())[:20]

def rid(bundle, code):
    return pid(bundle) + '-' + str(code)

def location(name):
    check(re.fullmatch('[a-zA-Z0-9_-]{1,76}', name), '无效的运行编号')
    base=Path(os.environ['LOCALAPPDATA'])/'HarmoFlow-Local'/'runs'
    p = base / name
    check(p.resolve() == p and p.parent.resolve() == base, '运行位置异常')
    return p

def no_credentials(value):
    check(isinstance(value,str) and not re.search(
        r'-----BEGIN [A-Z ]*PRIVATE KEY|(?:api[_-]?key|password|access_token)["\x27]?\s*[:=](?!=)\s*\S+|(?:bearer|api[_-]?key|password|access_token)\s+["\x27]?[a-z0-9._~-]{4,}|(?<![a-z0-9])(?:sk-(?:proj-)?[a-z0-9_-]{8,}|gh[pousr]_[a-z0-9_]{12,}|AIza[a-z0-9_-]{16,}|eyJ[a-z0-9_-]{10,}\.[a-z0-9_-]{4,}\.)',
        value,re.I),'内容中疑似含有凭据，请移除后再继续。',400)
    return value

def model(value):
    no_credentials(value)
    return text(value, 'Codex 模型标识', 2, 70, r'[a-zA-Z0-9][a-zA-Z0-9.-]*')

def spec_for(name, bundle, code, version, request):
    name = text(name, '应用名', 1, 30)
    check(not re.search(r'[\\/:*?"<>|]', name), '应用名包含不可用字符', 400)
    bundle = text(bundle, '包名', 5, 90, r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,}')
    check(not bundle.startswith(('com.huawei.', 'com.ohos.')),
          '此包名受保护，不可创建或操作')
    check(type(code) is int and 0 < code < 2**31, '版本码必须是正整数', 400)
    version = text(version, '版本号', 5, 28, r'[0-9]+\.[0-9]+\.[0-9]+')
    request = text(request, '应用需求', 6, 4000)
    no_credentials(request)
    no_credentials(name)
    return dict(name=name, bundle=bundle, versionCode=code, versionName=version, request=request)

def validate_design(doc):
    try:
        spec, checks = doc['spec'], doc['checks']
        text(spec['interface'], '设计说明', 5, 10000)
        contract(spec, checks)
        for step in checks['steps']:
            if step.get('tap'):
                text(step['tap'], '控件', 1, 100, r'[A-Za-z][\w.-]*')
            check(len(step['see']) <= 40, '验收断言过多')
            for key, val in step['see'].items():
                text(key, '观察控件', 1, 100, r'[A-Za-z][\w.-]*')
                text(val, '期望文本', 1, 800)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        raise Problem('设计未通过原生契约检查。需要至少三个含可见状态变化的验收步骤。') from None

def binding(doc):
    # Preserve the original binding byte-for-byte on every previously sealed version.
    fields=('spec','checks','model','provider') if 'provider' in doc else ('spec','checks','model')
    return hashed({k:doc[k] for k in fields})

def projection(d, expected, frozen=False):
    """Never equate an unverified HAP or a team archive with an independent UI pass."""
    doc = read(d/'contract.json')
    check(binding(doc)==binding(expected), '源码契约与当前设计不符')
    verified = local(d)
    b = read(d/'build.json')
    check(not frozen or verified['independent'], '验收证据封存缺失')
    v = read(d/'verification.json')
    photos = []
    media = assets(d,b)
    if media:
        store=read(d/'store/assets.json')
        for i,photo in enumerate(store['recipe']['photos'], 1):
            n = f'{i:02}.png'
            photos.append(dict(title=photo['title'],file='store/'+n,sha256=store['files'][n]))
    else:
        for step in doc['checks']['steps']:
            n = step['id']+'.png'
            if n in v['files']:
                photos.append(dict(title=step['id'],file='trials/'+v['trial']+'/'+n,sha256=v['files'][n]))
    identity = verified['identity']
    result = dict(identity=identity, trial=v['trial'], states=verified['ui']['states'],
        lint=read(d/'quality.json')['summary'], files=list(read(d/'quality.json')['files']),
        independent=bool(verified['independent']), localDigest=verified['local_digest'], screenshots=photos,
        built=b['time'], tested=v['tested'], media=bool(media), signed=None, origin='ARCHIVE' if frozen else 'NATIVE_RUN')
    if (d/'signed/verified.json').exists():
        signed=read(d/'signed/verified.json')
        check(signed['candidate_digest']==verified['local_digest'], '签名与本地候选不符')
        verify_file(d/'signed/release.app', signed['app_sha256'])
        result['signed']=signed['app_sha256']
    return result

@contextlib.contextmanager
def connection(path,write=False):
    db=sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory=sqlite3.Row
    try:
        db.execute('pragma foreign_keys=on')
        db.execute('pragma synchronous=FULL')
        db.execute('begin immediate' if write else 'begin')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()
