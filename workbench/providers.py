"""Codex CLI is optional. A model name never grants consent to run it."""
import os
from .core import check, model

def enabled():
    return os.getenv('HARMOFLOW_ENABLE_CODEX')=='1'

def choices(db):
    return dict(providers=[],provider=None,agents=[],codexEnabled=enabled())

def save_default(db,body):
    name=model(body.get('model'))
    db.execute("insert or replace into settings values('model',?)",(name,))
    return dict(model=name)

def attach(db,body,doc,default_model):
    check(body.get('provider','codex')=='codex','本地版只接入 Codex CLI。')
    doc['model']=model(body.get('model') or default_model)

def display_name(doc):
    return doc['model']

def present(doc):
    return None

def authorize(db,doc,body,action):
    check(enabled(),'尚未启用 Codex。请查看模型与工具中的启用步骤，需求可先保存到本机。',403)
    check(doc['model']!='default','请在创建版本时指定实际可用的模型名。',403)
    check(action in ('design','code') and body.get('allowOnce') is True,'需要确认本次模型任务。',403)
    if action=='code':
        check(os.getenv('DEVECO_STUDIO_HOME') and os.getenv('HARMOFLOW_CLI'),
              '请先配置 DevEco Studio 和 DevEco CLI，再重新启动服务。')
    return dict(consent=action)
