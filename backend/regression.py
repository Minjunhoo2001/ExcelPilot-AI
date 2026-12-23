"""Bounded local regressions. No LLM arithmetic or generated executable code."""
from math import isfinite
from typing import Literal
import numpy as np
from scipy import stats
from scipy.special import expit
from scipy.optimize import linprog
from pydantic import BaseModel, ConfigDict, Field
from openpyxl.utils import get_column_letter
from .agent import bounds
from .clean import Scalar, empty, key, numeric

MODELS={'linear':'线性回归','logistic':'Logistic 回归','cox':'Cox 回归'}

class Predictor(BaseModel):
    model_config=ConfigDict(extra='forbid')
    column:str=Field(min_length=1,max_length=120)
    kind:Literal['continuous','categorical']='continuous'
    reference:Scalar=None

class RegressionSpec(BaseModel):
    model_config=ConfigDict(extra='forbid')
    model:Literal['linear','logistic','cox']
    outcome:str=Field(min_length=1,max_length=120)
    event:Scalar=None # explicit event/category; never silently assume 1
    time:str=Field(default='',max_length=120)
    predictors:list[Predictor]=Field(min_length=1,max_length=15)
    mode:Literal['adjusted','univariate']='adjusted'

class RegressionRequest(RegressionSpec):
    selection:str=Field(max_length=40)
    rows:int=Field(ge=1,le=20000)
    columns:int=Field(ge=1,le=512)
    header:bool=True
    values:list[list[Scalar]]=Field(min_length=1,max_length=20000)

def finite(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and isfinite(v)
def display(v):
    return str(v) if not isinstance(v,bool) else ('TRUE' if v else 'FALSE')
def check_number(x):
    v=numeric(x)
    try:return float(v) if v is not None and isfinite(float(v)) else None
    except (OverflowError,ValueError):return None
def solve_info(info,score):
    if not np.all(np.isfinite(info)) or np.linalg.cond(info)>1e12:raise ValueError('信息矩阵奇异或病态；检查共线、稀疏组或完全分离')
    return np.linalg.solve(info,score)
def inverse(info):
    return solve_info(info,np.eye(len(info)))

def logistic_terms(X,y):
    def f(b):
        eta=X@b;p=expit(eta);w=expit(eta)*expit(-eta)
        return float(np.sum(y*eta-np.logaddexp(0,eta))),X.T@(y-p),X.T@(w[:,None]*X)
    return f

def cox_terms(X,t,e):
    # Descending times; all individuals tied at t belong to the same risk set.
    order=np.argsort(-t,kind='stable');X=X[order];t=t[order];e=e[order]
    ends=np.flatnonzero(np.r_[t[1:]!=t[:-1],True]);starts=np.r_[0,ends[:-1]+1]
    d=np.add.reduceat(e,starts);keep=d>0;idx=ends[keep];d=d[keep];times=t[idx]
    event_x=np.add.reduceat(X*e[:,None],starts,axis=0)[keep]
    def risk(b):
        eta=X@b
        # Prefix log-sum-exp avoids global shifts that underflow early risk sets.
        logden=np.logaddexp.accumulate(eta)[idx]
        # Fit works in standardized coordinates and caps eta to avoid overflow.
        if np.max(np.abs(eta))>300:raise ValueError('Cox 线性预测值过大，模型不稳定')
        z=np.exp(eta);den=np.cumsum(z)[idx]
        mu=np.cumsum(z[:,None]*X,axis=0)[idx]/den[:,None]
        return eta,z,den,mu,logden
    def weighted_info(z,den,mu,weights):
        # Sum of risk second moments via suffix sum; no n×p×p tensor.
        w=np.zeros(len(X));w[idx]=d*weights/den
        w=z*np.cumsum(w[::-1])[::-1]
        out=X.T@(w[:,None]*X)-mu.T@((d*weights)[:,None]*mu)
        return (out+out.T)/2
    def f(b):
        eta,z,den,mu,logden=risk(b)
        return float(e@eta-d@logden),event_x.sum(axis=0)-d@mu,weighted_info(z,den,mu,np.ones(len(d)))
    def ph(b):
        # Score test for a prespecified beta(t)=beta+gamma*centered log(t).
        # Nuisance adjustment via Schur complement of joint information.
        if len(times)<3:return None,None
        _,z,den,mu,_=risk(b);g=np.log(times);g-=np.average(g,weights=d)
        if np.max(np.abs(g))<1e-12:return None,None
        s=g@(event_x-d[:,None]*mu)
        I=weighted_info(z,den,mu,np.ones(len(d)))
        J=weighted_info(z,den,mu,g)
        K=weighted_info(z,den,mu,g*g)
        efficient=K-J.T@solve_info(I,J)
        diag=np.diag(efficient)
        p=[float(stats.chi2.sf(v*v/q,1)) if q>1e-10 else None for v,q in zip(s,diag)]
        try:global_p=float(stats.chi2.sf(s@solve_info(efficient,s),len(s)))
        except (ValueError,np.linalg.LinAlgError):global_p=None
        return p,global_p
    return f,ph

def fit_mle(f,p,model):
    b=np.zeros(p);null=f(b)[0]
    for iteration in range(100):
        ll,score,info=f(b)
        step=solve_info(info,score)
        if np.max(np.abs(step))<1e-8 and np.max(np.abs(score))<1e-5:
            if np.any(np.abs(b)>30):raise ValueError('系数过大，可能存在分离或单调似然')
            return b,inverse(info),ll,null,iteration+1
        accepted=False
        for j in range(30):
            trial=b+step*2.**(-j)
            if np.max(np.abs(trial))>50:continue
            try:new=f(trial)[0]
            except ValueError:continue
            if isfinite(new) and new>=ll-1e-10:
                b=trial;accepted=True;break
        if not accepted:break
    raise ValueError('模型未收敛；检查完全分离、单调似然、稀疏事件或共线性')

def logistic_separation(X,y):
    # Complete/quasi-complete separation: all signed margins >=0, at least one >0.
    # Bounded L1 surrogate via box constraints; nonzero sum margin suffices.
    A=(2*y-1)[:,None]*X
    out=linprog(-A.sum(axis=0),A_ub=-A,b_ub=np.zeros(len(y)),bounds=[(-1,1)]*X.shape[1],method='highs',options={'time_limit':5.0})
    if not out.success:raise ValueError('分离诊断未完成，请缩小模型或检查数据')
    if -out.fun>1e-6:raise ValueError('Logistic 存在完全或准完全分离；不输出不可靠 OR')

def run_regression(req):
    c,r,c2,r2=bounds(req.selection,req.rows,req.columns);w,h=c2-c+1,r2-r+1
    if w*h>200000 or len(req.values)!=h or any(len(row)!=w for row in req.values):raise ValueError('区域不匹配或超过 200,000 格')
    names=[str(req.values[0][j]).strip() if req.header and not empty(req.values[0][j]) else get_column_letter(c+j) for j in range(w)]
    rows=[row for row in req.values[int(req.header):] if not all(empty(v) for v in row)]
    if any(isinstance(v,float) and not isfinite(v) for row in rows for v in row):raise ValueError('存在非有限数值')
    def locate(s):
        matches=[j for j in range(w) if get_column_letter(c+j)==s.strip().upper()]
        if not matches:matches=[j for j in range(w) if names[j].casefold()==s.strip().casefold()]
        if len(matches)!=1:raise ValueError('无法识别唯一列 '+s)
        return matches[0]
    outcome=locate(req.outcome);time=locate(req.time) if req.model=='cox' else None
    pred=[(locate(p.column),p) for p in req.predictors]
    ids=[outcome]+([] if time is None else [time])+[j for j,_ in pred]
    if len(set(ids))!=len(ids):raise ValueError('结局、随访时间和预测变量必须不同')
    if req.model!='cox' and req.time:raise ValueError('时间列仅用于 Cox')
    binary=req.model!='linear'
    if binary:
        levels=list(dict.fromkeys(key(row[outcome]) for row in rows if not empty(row[outcome])))
        if len(levels)!=2 or empty(req.event) or key(req.event) not in levels:raise ValueError('结局必须恰好两个非空水平，并明确选择事件值')
        event_key=key(req.event);non_event=next(v for v in levels if v!=event_key)
    elif req.event is not None:raise ValueError('线性回归不使用事件编码')
    all_rows=[];forest=[];messages=[];warnings=[]
    def analyze_one(predictors,model_name):
        required=[j for j,_ in predictors]
        categories={}
        for j,p in predictors:
            if p.kind=='categorical':
                levels=list(dict.fromkeys(key(row[j]) for row in rows if not empty(row[j])))
                if not 2<=len(levels)<=20:raise ValueError(f'{names[j]} 分类水平须为 2–20 个')
                if empty(p.reference) or key(p.reference) not in levels:raise ValueError(f'请明确 {names[j]} 的参考水平')
                categories[j]=(key(p.reference),levels)
            elif p.reference is not None:raise ValueError(f'{names[j]} 连续变量无需参考水平')
        data=[];y=[];ts=[]
        for row in rows:
            yy= None if empty(row[outcome]) else float(key(row[outcome])==event_key) if binary else check_number(row[outcome])
            tt=check_number(row[time]) if time is not None else None
            if time is not None and tt is not None and tt<=0:raise ValueError('Cox 随访时间必须为正数')
            vals=[None if empty(row[j]) else key(row[j]) if j in categories else check_number(row[j]) for j in required]
            if yy is None or (time is not None and tt is None) or any(v is None for v in vals):continue
            y.append(yy);ts.append(tt);data.append(vals)
        if not data:raise ValueError('无完整记录')
        y=np.asarray(y,float);N=len(y);events=int(y.sum()) if binary else None
        cols=[];terms=[];refs=[]
        for k,(j,p) in enumerate(predictors):
            vals=[row[k] for row in data]
            if j in categories:
                ref,levels=categories[j]
                if set(vals)!=set(levels):raise ValueError(f'{names[j]} 有分类水平在完整案例中消失')
                for level in levels:
                    if level==ref:continue
                    # Distinguish numeric and text labels if mixed.
                    term=f'{names[j]} [{display(level[1])} ({level[0]}) vs {display(ref[1])} ({ref[0]})]'
                    cols.append([float(v==level) for v in vals]);terms.append(term);refs.append(display(ref[1])+' ('+ref[0]+')')
            else:cols.append(vals);terms.append(names[j]);refs.append('')
        if len(cols)>30:raise ValueError('展开后预测参数超过 30 个')
        raw=np.asarray(cols,float).T;mu=raw.mean(axis=0);sd=raw.std(axis=0)
        if np.any(~np.isfinite(sd)) or np.any(sd<=0):raise ValueError('存在常数或不稳定预测变量')
        Z=(raw-mu)/sd;k=Z.shape[1]
        if N<=k+2 or np.linalg.matrix_rank(Z)!=k or np.linalg.cond(Z)>1e6:raise ValueError('样本数不足或预测变量完全/严重共线')
        vif=np.diag(inverse(Z.T@Z/N))
        if np.any(vif>5):warnings.append(model_name+'：存在 VIF > 5 的参数')
        X=np.column_stack([np.ones(N),Z]) if req.model!='cox' else Z
        fit_label='';ph_p=[None]*k;global_ph=None;r2=None;ll=None;iterations=None
        if req.model=='linear':
            b=np.linalg.lstsq(X,y,rcond=None)[0];res=y-X@b;sse=res@res;sst=np.sum((y-y.mean())**2);df=N-X.shape[1]
            if sst<=0 or sse<=np.finfo(float).eps*sst:raise ValueError('结局恒定或完美拟合，无法计算可靠标准误')
            cov=sse/df*inverse(X.T@X);r2=1-sse/sst
            crit=stats.t.ppf(.975,df);dist=stats.t(df);fit_label='OLS；经典同方差标准误；R²'
        else:
            if events<2 or (req.model=='logistic' and N-events<2):raise ValueError('有效事件或对照不足')
            if events<10*k or (req.model=='logistic' and N-events<10*k):warnings.append(model_name+'：每参数事件/对照偏少，估计可能不稳定')
            if req.model=='logistic':
                logistic_separation(X,y)
                f=logistic_terms(X,y);b,cov,ll,_,iterations=fit_mle(f,X.shape[1],req.model)
                null=np.sum(y*np.log(y.mean())+(1-y)*np.log1p(-y.mean()));r2=1-ll/null;fit_label='Logistic MLE；McFadden 伪 R²'
            else:
                f,ph=cox_terms(X,np.asarray(ts,float),y)
                b,cov,ll,_,iterations=fit_mle(f,k,req.model);fit_label='Cox 部分似然；Breslow 并列时间'
                try:
                    p,global_ph=ph(b)
                    if p is not None:ph_p=p
                except (ValueError,np.linalg.LinAlgError):warnings.append(model_name+'：PH 诊断不可计算')
                if global_ph is not None and global_ph<.05:warnings.append(model_name+'：log(time) 交互全局 PH 诊断 P<0.05')
            crit=stats.norm.ppf(.975);dist=stats.norm
        # Undo standardization, including intercept's covariance.
        if req.model!='cox':
            T=np.zeros((k+1,k+1));T[0,0]=1;T[0,1:]=-mu/sd;T[1:,1:]=np.diag(1/sd)
            b=T@b;cov=T@cov@T.T
            terms=['截距']+terms;refs=['']+refs;vifs=[None]+list(vif);ph_p=[None]+ph_p
        else:
            b=b/sd;cov=cov/sd[:,None]/sd[None,:];vifs=list(vif)
        se=np.sqrt(np.diag(cov));lo=b-crit*se;hi=b+crit*se
        if np.any(~np.isfinite(b)) or np.any(~np.isfinite(se)) or np.any(se<=0):raise ValueError('参数或标准误不稳定')
        with np.errstate(over='ignore',under='ignore'):
            effect=b if not binary else np.exp(b);low=lo if not binary else np.exp(lo);high=hi if not binary else np.exp(hi)
        if not np.all(np.isfinite([effect,low,high])) or (binary and np.any(low<=0)):raise ValueError('效应区间溢出，检查量纲或不稳定模型')
        ps=2*dist.sf(np.abs(b/se))
        for i,term in enumerate(terms):
            # numeric P retained, display column prevents underflow interpreted as exact zero
            p=float(ps[i]);ptext='<0.001' if p<.001 else f'{p:.4g}'
            all_rows.append([model_name,term,refs[i],N,len(rows)-N,events,float(b[i]),float(se[i]),float(effect[i]),float(low[i]),float(high[i]),p,ptext,None if vifs[i] is None else float(vifs[i]),ph_p[i],None if global_ph is None else float(global_ph),None if r2 is None else float(r2),None if ll is None else float(ll),iterations,fit_label])
            if term!='截距':forest.append({'label':term,'estimate':float(effect[i]),'low':float(low[i]),'high':float(high[i]),'p':p})
        messages.append(f'{model_name}: N={N}, 排除={len(rows)-N}'+(f', 事件={events}' if binary else '')+'；'+fit_label)
    if req.mode=='univariate':
        for j,p in pred:
            try:analyze_one([(j,p)],names[j])
            except (ValueError,np.linalg.LinAlgError) as e:warnings.append(names[j]+' 未拟合：'+str(e))
        if not all_rows:raise ValueError('所有单因素模型均失败：'+'；'.join(warnings))
        warnings.append('单因素各自完整案例，N 可能不同；未校正多重检验')
    else:analyze_one(pred,'多因素' if len(pred)>1 else '单因素')
    scale='β' if not binary else 'OR' if req.model=='logistic' else 'HR'
    header=['模型','变量/比较','参考组','有效 N','排除 N','事件 N','β','SE(β)',scale,'95% CI 下限','95% CI 上限','P 值(数值)','P 值(显示)','VIF','PH 分量 P','PH 全局 P','R² / 伪R²','logLik','迭代次数','方法']
    coding=f'结局：{names[outcome]}'+(f'；事件={display(req.event)} ({event_key[0]})，非事件={display(non_event[1])} ({non_event[0]})' if binary else '')+(f'；时间={names[time]}（原单位）' if time is not None else '')
    # Preserve coding and failure notices within exported table, not sidebar only.
    notes=[['设置',coding]+[None]*18]+[['说明',n]+[None]*18 for n in messages+warnings]
    if req.model=='cox':notes.append(['说明','PH：基于中心化 log(time) 交互的 score 检验（单参数及全局）；仅检验该时间变化形式，非 Schoenfeld 标准实现。']+[None]*18)
    return {'table':[header]+all_rows+notes,'message':coding+'；'+'；'.join(messages+warnings),'chart':{'kind':'forest','title':MODELS[req.model]+' · '+scale+' (95% CI)','scale':scale,'points':forest[:60]},'warnings':warnings}
