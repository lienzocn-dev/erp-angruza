"""ERP owner workspace. All production transport calls are GET only."""
import json, re, time, urllib.request, urllib.error
from urllib.parse import urlencode

class Problem(Exception):
    def __init__(self, message, status=400):
        self.status=status
        super().__init__(message)

def require(ok, message='参数不正确', status=400):
    if not ok:
        raise Problem(message,status)

def number(value):
    value=str(value)
    require(re.fullmatch('[1-9][0-9]{0,22}',value),'编号无效')
    return value

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def reader(token):
    opener=urllib.request.build_opener(NoRedirect())
    def get(path,params=None,headers=None):
        require(re.fullmatch('/[A-Za-z0-9_/-]+',path))
        url='https://api.mercadolibre.com'+path
        if params:
            url+='?'+urlencode(params)
        req=urllib.request.Request(url,headers={**(headers or {}),'Authorization':'Bearer '+token,'Accept':'application/json'})
        try:
            with opener.open(req,timeout=12) as resp:
                return json.loads(resp.read(4000000))
        except urllib.error.HTTPError as e:
            error=Problem({401:'授权暂不可用',403:'平台拒绝访问，请核对账号模式和接口资格',429:'平台限流，请稍后再试',404:'平台未找到记录'}.get(e.code,'平台读取失败')+' · HTTP '+str(e.code),424)
            if e.code==403:
                try:
                    if b'PA_UNAUTHORIZED_RESULT_FROM_POLICIES' in e.read(8192):
                        error=Problem('平台访问策略拒绝 · HTTP 403 · 具体限制待核实',424)
                except (OSError,KeyError,AttributeError):pass
            error.upstream=e.code
            error.wait=(e.headers or {}).get('Retry-After')
            raise error from None
        except Exception:
            raise Problem('平台响应异常，请稍后重试',424) from None
    return get

def page(rows,more=False,**extra):
    return dict(rows=rows,more=bool(more),**extra)

def question(q,seller):
    require(str(q.get('seller_id'))==seller,'问题不属于当前店铺',403)
    return dict(id=number(q['id']),title=str(q.get('item_id','')),status=q['status'],
                text=q.get('text') or '',date=q.get('date_created',''),
                answer=(q.get('answer') or {}).get('text',''),
                reply=q['status']=='UNANSWERED' and not any(q.get(k) for k in ('answer','deleted_from_listing','hold')))

def inbox(get,uid,site,p):
    uid=number(uid)
    cbt=site=='CBT'
    prefix='/marketplace' if cbt else ''
    action=p['action']
    offset=int(p.get('offset',0))
    require(0<=offset<=10000)
    if action=='questions':
        status=p.get('status','UNANSWERED')
        require(status in ('UNANSWERED','ANSWERED'))
        query=dict(seller_id=uid,status=status,limit=20,offset=offset,sort_fields='date_created',sort_types='DESC')
        if not cbt:query['api_version']=4
        data=get(prefix+'/questions/search',query)
        rows=[question(q,uid) for q in data['questions']]
        return page(rows,rows and offset+len(rows)<int(data.get('total',data.get('paging',{}).get('total',0))))
    if action=='unread':
        query=dict(tag='post_sale',role='seller')
        if cbt:query['user_id']=uid
        data=get(prefix+'/messages/unread',query)
        rows=[]
        for r in data['results']:
            match=re.fullmatch(r'(?:/messages)?/packs/([0-9]+)(?:/sellers/([0-9]+))?',r['resource'])
            require(match and (not match[2] or match[2]==uid),'无法确认未读消息的店铺归属',403)
            rows.append(dict(id=number(match[1]),title='包裹 '+match[1],status=str(r.get('count',1))+' 条未读'))
        return page(rows)
    target=number(p.get('id'))
    if action=='question':
        q=get(prefix+'/questions/'+target,{} if cbt else {'api_version':4})
        row=question(q,uid)
        require(row['id']==target)
        return dict(rows=[row],reply=row['reply'],limit=1000)
    require(action=='thread')
    path='/packs/'+target+('' if cbt else '/sellers/'+uid)
    data=get(prefix+'/messages'+path,dict(tag='post_sale',mark_as_read='false',limit=20,offset=offset))
    state=data.get('conversation_status') or {}
    route=state.get('path') or path
    if not cbt and route=='/packs/'+target+'/seller/'+uid:route=path
    require(route==path or (not cbt and re.fullmatch(path+r'/conversations/[a-zA-Z0-9_-]+',route)),'不支持的会话路径',409)
    rows=[]
    for m in data['messages']:
        sender=str((m.get('from') or {}).get('user_id',''))
        to=m.get('to') or {}
        if isinstance(to,list):to=to[0] if len(to)==1 else {}
        recipient=str(to.get('user_id',''))
        require(uid in (sender,recipient),'无法确认会话归属',403)
        dates=m.get('message_date') or {}
        rows.append(dict(id=str(m['id']),title='店铺' if sender==uid else '买家 / 平台',
                         date=dates.get('created') or m.get('date_created') or '',
                         text=m.get('text') or '［非文本消息］',mine=sender==uid,peer=recipient if sender==uid else sender))
    rows.sort(key=lambda m:m['date'])
    limit=min(2000,int(data.get('seller_max_message_length') or state.get('seller_max_message_length') or 350))
    ready=bool(rows and offset==0 and not rows[-1]['mine'] and state.get('status') in ('active','open','enabled') and not state.get('blocked') and limit>0)
    return page(rows,rows and offset+len(rows)<int((data.get('paging') or {}).get('total',0)),reply=ready,limit=limit,route=route,status=state.get('status','未知'))

def preview(get,uid,site,p):
    # Never trust a browser-provided destination or conversation state.
    kind=p.get('kind')
    require(kind in ('question','thread'))
    target=number(p.get('id'))
    latest=inbox(get,uid,site,dict(action=kind,id=target))
    require(latest['reply'] and latest['rows'][-1]['id']==p.get('last'),'会话已变化或暂不可回复，请刷新',409)
    text=p.get('text','').strip()
    require(0<len(text)<=latest['limit'] and not re.search(r'[\x00-\x09\x0b-\x1f\x7f-\x9f]',text),'回复为空、过长或包含控制字符')
    cbt=site=='CBT'
    if kind=='question':
        return ('/marketplace' if cbt else '')+'/answers',dict(question_id=int(target),text=text)
    route=latest['route']
    if cbt:return '/marketplace/messages'+route,dict(text=text)
    peer=number(latest['rows'][-1]['peer'])
    if '/conversations/' in route:
        require(peer=={'MLM':'3037204279','MLA':'3037674934'}.get(site),'请在平台核对代理会话身份',409)
    return '/messages'+route+'?tag=post_sale',{'from':{'user_id':uid},'to':{'user_id':peer},'text':text}
