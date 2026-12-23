"""Binary score evaluation and right-censored survival analysis, offline."""
from math import isfinite
from typing import Literal
import numpy as np
from scipy import stats
from pydantic import BaseModel, ConfigDict, Field
from openpyxl.utils import get_column_letter
from .agent import bounds
from .clean import Scalar, empty, key, numeric

METHODS={'roc':'ROC / 分类评价','km':'Kaplan–Meier 生存分析'}

class EvaluationSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    method:Literal['roc','km']
    outcome:str=Field(min_length=1,max_length=120)
    event:Scalar
    score:str=Field(default='',max_length=120)
    direction:Literal['high','low']='high'
    threshold_mode:Literal['youden','manual']='youden'
    threshold:float|None=None
    time:str=Field(default='',max_length=120)
    group:str=Field(default='',max_length=120)

class EvaluationRequest(EvaluationSpec):
    selection:str=Field(max_length=40)
    rows:int=Field(ge=1,le=20000)
    columns:int=Field(ge=1,le=512)
    header:bool=True
    values:list[list[Scalar]]=Field(min_length=1,max_length=20000)

def number(v):
    x=numeric(v)
    try:return float(x) if x is not None and isfinite(float(x)) else None
    except (OverflowError,ValueError):return None

def label(k):
    v=k[1]
    return str(v)+(' [文本]' if k[0]=='text' else ' [数值]' if k[0]=='number' else ' [布尔]')

def ratio(n,d):return float(n/d) if d else None

def combine(headers,blocks):
    """Place independent rectangular result blocks side by side, not n+summary rows."""
    h=max(map(len,blocks));widths=[len(x) for x in headers]
    if h+1>20000:raise ValueError('结果曲线超过工作表行数限制；请缩小选区')
    return [sum(headers,[])]+[sum([b[i] if i<len(b) else [None]*w for b,w in zip(blocks,widths)],[]) for i in range(h)]

def roc_analysis(y,s,req,context,excluded):
    y=np.asarray(y,bool);s=np.asarray(s,float);n=len(y);m=int(y.sum());k=n-m
    if not m or not k:raise ValueError('完整案例必须同时包含阳性与阴性')
    z=s if req.direction=='high' else -s
    p=np.sort(z[y]);q=np.sort(z[~y])
    # DeLong structural components with ties receiving half credit (O(n log n)).
    vpl=(np.searchsorted(q,p,'left')+np.searchsorted(q,p,'right'))/(2*k)
    vnl=1-(np.searchsorted(p,q,'left')+np.searchsorted(p,q,'right'))/(2*m)
    auc=float(vpl.mean());se=lo=hi=None;warnings=[]
    if m>1 and k>1:
        se=float(np.sqrt(vpl.var(ddof=1)/m+vnl.var(ddof=1)/k))
        lo=max(0.,auc-stats.norm.ppf(.975)*se);hi=min(1.,auc+stats.norm.ppf(.975)*se)
        if se==0:warnings.append('DeLong 估计方差为零；边界区间不代表无抽样不确定性')
    else:warnings.append('至少一类少于 2 例；无法计算 DeLong 95% CI')
    if min(m,k)<20:warnings.append('至少一类少于 20 例；渐近置信区间需谨慎')
    # Descending score; include equal scores in one step, no artificial finite threshold.
    ix=np.argsort(-z,kind='stable');zz=z[ix];yy=y[ix]
    ends=np.flatnonzero(np.r_[zz[1:]!=zz[:-1],True])
    tp=np.cumsum(yy,dtype=np.int64)[ends];fp=(ends+1)-tp
    tpr=tp/m;fpr=fp/k;J=tpr-fpr
    # Deterministic tie break: highest direction-adjusted threshold (fewest predicted positives);
    # include the all-negative sentinel as a possible optimum (especially reversed scores).
    if req.threshold_mode=='youden':
        best=int(np.argmax(np.r_[0.,J]))-1
        usez=None if best<0 else float(zz[ends[best]])
        chosen=np.zeros(n,bool) if usez is None else z>=usez
        warnings.append('Youden 阈值在当前样本上选择；需在独立验证集中复核，避免乐观偏倚')
    else:
        if req.threshold is None or not isfinite(req.threshold):raise ValueError('请输入有限的数值阈值')
        usez=req.threshold if req.direction=='high' else -req.threshold
        chosen=z>=usez
    cutoff=None if usez is None else float(usez if req.direction=='high' else -usez)
    a=int(np.sum(chosen&y));b=int(np.sum(chosen&~y));c=k-b;d=m-a
    sen=ratio(a,m);spe=ratio(c,k);ppv=ratio(a,a+b);npv=ratio(c,c+d);acc=ratio(a+c,n)
    f1=ratio(2*a,2*a+b+d);ba=(sen+spe)/2
    info=[['有效 N',n,'完整案例'],['排除 N',excluded,'结局缺失或评分缺失/非数值'],['阳性 N',m,context],['阴性 N',k,'唯一非事件水平'],
          ['AUC',auc,'并列评分给予半分'],['DeLong SE',se,'结构分量方差'],['95% CI 下限',lo,'正态近似，截断至 [0,1]'],['95% CI 上限',hi,'正态近似，截断至 [0,1]'],
          ['阈值模式',req.threshold_mode,'Youden 或预先指定'],['阈值',cutoff,'全部预测阴性（无有限阈值）' if cutoff is None else ('评分 ≥ 阈值为阳性' if req.direction=='high' else '评分 ≤ 阈值为阳性')],
          ['TP',a,'实际阳性/预测阳性'],['FP',b,'实际阴性/预测阳性'],['TN',c,'实际阴性/预测阴性'],['FN',d,'实际阳性/预测阴性'],
          ['Sensitivity',sen,'TP/(TP+FN)'],['Specificity',spe,'TN/(TN+FP)'],['Accuracy',acc,'(TP+TN)/N'],['Balanced accuracy',ba,'(Sensitivity+Specificity)/2'],['PPV / Precision',ppv,'TP/(TP+FP)'],['NPV',npv,'TN/(TN+FN)'],['F1',f1,'2TP/(2TP+FP+FN)'],['Youden J',sen+spe-1,'Sensitivity+Specificity−1']]
    info+=[['说明',x,None] for x in warnings]
    curve=[[None,0.,0.,0,0,k,m]]+[[float(v if req.direction=='high' else -v),float(f),float(t),int(a1),int(b1),int(k-b1),int(m-a1)] for v,f,t,a1,b1 in zip(zz[ends],fpr,tpr,tp,fp)]
    chart={'kind':'roc','title':'ROC 曲线','auc':auc,'lower':lo,'upper':hi,'points':[[row[1],row[2]] for row in curve],'cutoff':cutoff,'operating':[1-spe,sen],'metrics':{'tp':a,'fp':b,'tn':c,'fn':d,'sensitivity':sen,'specificity':spe,'accuracy':acc,'balanced':ba,'ppv':ppv,'npv':npv,'f1':f1},'n':n}
    table=combine([['指标','数值','说明'],['评分阈值','FPR','TPR','TP','FP','TN','FN']],[info,curve])
    return {'table':table,'chart':chart,'message':f'{context}；N={n}，排除={excluded}；AUC={auc:.4f}；'+('；'.join(warnings) if warnings else '阈值评价基于当前样本'),'warnings':warnings}

def km_analysis(t,e,g,req,context,excluded):
    t=np.asarray(t,float);e=np.asarray(e,bool);n=len(t);groups=list(dict.fromkeys(g));warnings=[]
    if not n:raise ValueError('没有完整随访记录')
    if len(groups)>10:raise ValueError('KM 分组最多 10 个水平')
    if req.group and len(groups)<2:raise ValueError('分组分析需要至少两个完整案例组；总体曲线请清空分组')
    maxt=float(t.max());ticks=list(np.linspace(0,maxt,5));curves=[];summaries=[];detail=[];riskrows=[];observed=[];expected=[]
    eventtimes=np.unique(t[e]);N=[];D=[]
    for group in groups:
        mask=np.array([v==group for v in g]);tt=t[mask];ee=e[mask];nn=len(tt);name='总体' if group is None else label(group)
        times,ix,counts=np.unique(tt,return_inverse=True,return_counts=True);dc=np.bincount(ix,weights=ee.astype(float)).astype(int);cc=counts-dc;nr=nn-np.r_[0,np.cumsum(counts[:-1])]
        surv=1.;varsum=0.;med=None;pts=[[0.,1.,1.,1.,0]];censors=[]
        for tm,ni,di,ci in zip(times,nr,dc,cc):
            if di:
                surv*=1-di/ni
                if di<ni:varsum+=di/(ni*(ni-di))
                if med is None and surv<=.5:med=float(tm)
            if 0<surv<1:
                # Greenwood log-log CI; clip underflow/overflow at extreme tails.
                log_s=np.log(surv);z=stats.norm.ppf(.975)*np.sqrt(varsum)/abs(log_s)
                with np.errstate(over='ignore',under='ignore'):
                    low=float(np.exp(-np.exp(np.log(-log_s)+z)));high=float(np.exp(-np.exp(np.log(-log_s)-z)))
            else:low=high=float(surv)
            detail.append([name,float(tm),int(ni),int(di),int(ci),float(surv),low,high])
            pts.append([float(tm),float(surv),low,high,int(ci)])
            if ci:censors.append([float(tm),float(surv),int(ci)])
        events=int(ee.sum());summaries.append([name,nn,events,nn-events,med,float(tt.max())])
        if not events:warnings.append(f'{name} 无事件；中位生存期未达到')
        elif med is None:warnings.append(f'{name} 中位生存期未达到')
        if nn<10:warnings.append(f'{name} 样本少于10，尾部估计不稳定')
        risks=[int(np.sum(tt>=x)) for x in ticks]
        riskrows.append([name,*risks]);curves.append({'label':name,'n':nn,'events':events,'median':med,'points':pts,'censors':censors,'risk':risks})
        # At-risk and events per common event time (events processed before censors at ties).
        N.append(nn-np.searchsorted(np.sort(tt),eventtimes,'left'))
        et=np.sort(tt[ee]);D.append(np.searchsorted(et,eventtimes,'right')-np.searchsorted(et,eventtimes,'left'))
    stat=pval=df=None;N=np.array(N,dtype=float).T;D=np.array(D,dtype=float).T;ng=len(groups)
    if ng>1 and len(eventtimes):
        total=N.sum(axis=1);dtotal=D.sum(axis=1);probs=N/total[:,None];ex=dtotal[:,None]*probs
        score=(D-ex).sum(axis=0);fac=np.divide(dtotal*(total-dtotal),total-1,out=np.zeros_like(total),where=total>1)
        cov=np.diag((fac[:,None]*probs).sum(axis=0))-probs.T@(fac[:,None]*probs)
        sub=cov[:-1,:-1]
        if np.linalg.matrix_rank(sub)==ng-1 and np.linalg.cond(sub)<1e12:
            stat=float(score[:-1]@np.linalg.solve(sub,score[:-1]));stat=max(0.,stat);df=ng-1;pval=float(stats.chi2.sf(stat,df))
        else:warnings.append('Log-rank 风险集信息矩阵秩亏；P 值不可估计')
        observed=D.sum(axis=0).tolist();expected=ex.sum(axis=0).tolist()
    else:
        observed=[int(e.sum())] if ng==1 else [0]*ng;expected=observed
    summaryheader=['组别','有效 N','事件数','删失数','KM 中位生存期','最大随访时间','Log-rank 观察事件','Log-rank 期望事件']
    summaries=[row+[float(o),float(x)] for row,o,x in zip(summaries,observed,expected)]
    info=[['有效 N',n,context],['排除 N',excluded,'状态、时间或分组缺失/时间非数值'],['事件数',int(e.sum()),'右删失，原时间单位'],['Log-rank χ²',stat,'总体组间比较'],['自由度',df,'单组或信息不足为空'],['P 值',pval,'渐近 χ²'],['CI 方法','Greenwood log-log','S=0/1 时显示退化边界；不代表确定性'],['中位生存期','首次 S(t)≤0.5','未达到留空']]+[['说明',v,None] for v in warnings]
    detailheader=['曲线组','时间','风险集 N','事件 d','删失 c','S(t)','95% CI 下限','95% CI 上限']
    riskheader=['风险表组']+[f't={x:.6g}' for x in ticks]
    table=combine([['指标','数值','说明'],summaryheader,detailheader,riskheader],[info,summaries,detail,riskrows])
    return {'table':table,'chart':{'kind':'km','title':'Kaplan–Meier 生存曲线','curves':curves,'ticks':ticks,'maxTime':maxt,'p':pval,'chi2':stat,'df':df,'n':n},'message':f'{context}；N={n}，排除={excluded}，事件={int(e.sum())}；'+(f'Log-rank P={pval:.4g}' if pval is not None else 'Log-rank 未计算')+'；'+'；'.join(warnings),'warnings':warnings}

def run_evaluation(req):
    c,r,c2,r2=bounds(req.selection,req.rows,req.columns);w,h=c2-c+1,r2-r+1
    if w*h>200000 or len(req.values)!=h or any(len(row)!=w for row in req.values):raise ValueError('区域不匹配或超过 200,000 格')
    names=[str(req.values[0][j]).strip() if req.header and not empty(req.values[0][j]) else get_column_letter(c+j) for j in range(w)]
    rows=[row for row in req.values[int(req.header):] if not all(empty(v) for v in row)]
    if any(isinstance(v,float) and not isfinite(v) for row in rows for v in row):raise ValueError('存在非有限数值')
    def loc(s):
        ix=[j for j in range(w) if get_column_letter(c+j)==s.strip().upper()]
        if not ix:ix=[j for j in range(w) if names[j].casefold()==s.strip().casefold()]
        if len(ix)!=1:raise ValueError('无法识别唯一列 '+s)
        return ix[0]
    outcome=loc(req.outcome);levels=list(dict.fromkeys(key(row[outcome]) for row in rows if not empty(row[outcome])))
    if empty(req.event) or key(req.event) not in levels or len(levels)>2 or (req.method=='roc' and len(levels)!=2):raise ValueError('请明确事件/阳性值；状态列需二分类（KM 允许全事件）')
    ev=key(req.event);context=f'{names[outcome]}：事件/阳性={label(ev)}'
    if req.method=='roc':
        if req.time or req.group:raise ValueError('ROC 不使用随访时间或分组')
        score=loc(req.score)
        if score==outcome:raise ValueError('评分与结局必须是不同列')
        pairs=[(key(row[outcome])==ev,x) for row in rows if not empty(row[outcome]) and (x:=number(row[score])) is not None]
        if not pairs:raise ValueError('无完整案例')
        y,s=zip(*pairs);return roc_analysis(y,s,req,context+'；评分='+names[score]+'；'+('高分为阳性' if req.direction=='high' else '低分为阳性'),len(rows)-len(pairs))
    if req.score or req.threshold is not None:raise ValueError('KM 不使用评分或阈值')
    time=loc(req.time);group=loc(req.group) if req.group else None
    if len({outcome,time}|({group} if group is not None else set()))!=2+int(group is not None):raise ValueError('时间、状态、分组必须是不同列')
    data=[]
    for row in rows:
        x=number(row[time])
        if x is not None and x<=0:raise ValueError('随访时间必须为正数；请核对零/负值')
        if x is None or empty(row[outcome]) or (group is not None and empty(row[group])):continue
        data.append((x,key(row[outcome])==ev,key(row[group]) if group is not None else None))
    if not data:raise ValueError('无完整随访案例')
    t,e,g=zip(*data)
    return km_analysis(t,e,g,req,context+'；时间='+names[time]+('；分组='+names[group] if group is not None else '；总体'),len(rows)-len(data))
