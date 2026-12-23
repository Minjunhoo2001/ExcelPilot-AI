"""Bounded deterministic analysis; no model receives the source values."""
from collections import defaultdict
from math import isfinite, factorial, sqrt
from itertools import permutations
import re
from scipy.stats import pearsonr, t as student_t
from statistics import mean, median, stdev, correlation
from typing import Literal
from pydantic import BaseModel, Field
from openpyxl.utils.cell import get_column_letter
from .agent import bounds
from .clean import Scalar, numeric, empty, key

class AnalysisRequest(BaseModel):
    selection:str
    rows:int=Field(ge=1,le=20000)
    columns:int=Field(ge=1,le=512)
    header:bool=True
    values:list[list[Scalar]]
    action:Literal['describe','group','pearson','spearman','histogram','scatter']
    x:str=Field(default='',max_length=120)
    y:str=Field(default='',max_length=120)

def ranks(values):
    order=sorted(range(len(values)),key=values.__getitem__)
    result=[0.0]*len(values)
    i=0
    while i<len(order):
        j=i+1
        while j<len(order) and values[order[j]]==values[order[i]]:j+=1
        for k in range(i,j):result[order[k]]=(i+1+j)/2
        i=j
    return result

def percentile(a,p):
    k=(len(a)-1)*p;i=int(k)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(k-i)

def correlation_test(u,v,action):
    """Return coefficient, two-sided p and method. Small Spearman uses exact
    permutation of paired Y ranks (including ties); larger samples use t approximation."""
    n=len(u)
    if n<2 or len(set(u))<2 or len(set(v))<2:return None,None,'样本不足或常数列'
    if action=='pearson':
        if n==2:return correlation(u,v),None,'有效配对少于 3，不计算 P 值'
        result=pearsonr(u,v)
        return float(result.statistic),float(result.pvalue),'Pearson 双侧检验（独立配对、正态假设）'
    u,v=ranks(u),ranks(v)
    rho=max(-1.0,min(1.0,correlation(u,v)))
    if n<3:return rho,None,'有效配对少于 3，不计算 P 值'
    if n<=8:
        # Doubled ranks and centered integer scores avoid floating-point tie ambiguity.
        x=[round(2*a) for a in u];y=[round(2*b) for b in v]
        sx,sy=sum(x),sum(y)
        x=[n*a-sx for a in x];y=[n*b-sy for b in y]
        observed=abs(sum(a*b for a,b in zip(x,y)))
        extreme=sum(abs(sum(a*b for a,b in zip(x,p)))>=observed for p in permutations(y))
        return rho,extreme/factorial(n),'Spearman 双侧精确置换检验（含并列秩，N ≤ 8）'
    p=0.0 if abs(rho)==1 else float(2*student_t.sf(abs(rho)*sqrt((n-2)/(1-rho*rho)),n-2))
    return rho,p,'Spearman 双侧 t 近似（小样本或大量并列秩时谨慎解释）'

def analyze(req):
    c,r,c2,r2=bounds(req.selection,req.rows,req.columns)
    w,h=c2-c+1,r2-r+1
    if w*h>200000 or len(req.values)!=h or any(len(row)!=w for row in req.values):raise ValueError('选区不匹配或超过 200,000 格')
    if any(isinstance(v,float) and not isfinite(v) for row in req.values for v in row):raise ValueError('存在非有限数值')
    names=[str(req.values[0][j]) if req.header and not empty(req.values[0][j]) else get_column_letter(c+j) for j in range(w)]
    first=r+int(req.header)
    if first>r2:raise ValueError('数据区域只有表头，没有记录')
    def locate(s):
        v=s.strip()
        # An explicit single-column address can limit the row span.
        if re.fullmatch(r'\$?[A-Za-z]{1,3}\$?[1-9]\d*(?::\$?[A-Za-z]{1,3}\$?[1-9]\d*)?',v):
            a,b,d,e=bounds(v.upper(),req.rows,req.columns)
            if a!=d:raise ValueError(f'{v} 必须是单列范围')
            if not(c<=a<=c2 and r<=b<=e<=r2):raise ValueError(f'{v} 超出数据区域 {req.selection}')
            b=max(b,first)
            if b>e:raise ValueError(f'{v} 不含数据行，请排除表头')
            return a-c,(b,e)
        idx=[j for j in range(w) if get_column_letter(c+j)==v.upper().removesuffix('列').strip()]
        if not idx:idx=[j for j in range(w) if names[j]==v]
        if len(idx)!=1:raise ValueError(f'无法唯一识别“{v}”：请输入列字母、唯一表头或单列区域（如 D2:D7）')
        return idx[0],None
    action=req.action
    xspec=locate(req.x) if req.x.strip() or action!='describe' else None
    yspec=locate(req.y) if action in ('group','pearson','spearman','scatter') else None
    spans=[p[1] for p in (xspec,yspec) if p is not None and p[1] is not None]
    if len(spans)==2 and spans[0]!=spans[1]:
        raise ValueError('X 与 Y 的行范围不一致；必须选择相同的起止行，才能保证同一行样本配对')
    lo,hi=spans[0] if spans else (first,r2)
    # Retain row positions until pairing; exclude only wholly blank records.
    data=[row for row in req.values[lo-r:hi-r+1] if not all(empty(v) for v in row)]
    if not data:raise ValueError('没有有效记录')
    def numbers(j):return [n for row in data if (n:=numeric(row[j])) is not None]
    def finite(x):return x if x is None or isfinite(x) else None
    action=req.action; chart=None
    if action=='describe':
        table=[['变量','有效数值 N','缺失','非数值','均值','样本 SD','最小值','Q1','中位数','Q3','最大值']]
        for j in [xspec[0]] if xspec else range(w):
            a=sorted(numbers(j));miss=sum(empty(row[j]) for row in data)
            table.append([names[j],len(a),miss,len(data)-miss-len(a),mean(a) if a else None,stdev(a) if len(a)>1 else None,*([a[0],percentile(a,.25),median(a),percentile(a,.75),a[-1]] if a else [None]*5)])
        message='描述性统计：四分位数采用线性插值，SD 为样本标准差。非数值和缺失不参与数值统计。'
    elif action=='group':
        x,y=xspec[0],yspec[0]; groups=defaultdict(list); labels={};counts=defaultdict(int)
        for row in data:
            if empty(row[x]):continue
            k=key(row[x]);labels[k]=row[x];counts[k]+=1
            n=numeric(row[y])
            if n is not None:groups[k].append(n)
        if not counts:raise ValueError('分组列没有有效记录')
        table=[[names[x],'记录数','有效 N','总和','均值','中位数']]
        for k,n in counts.items():
            a=groups[k];table.append([labels[k],n,len(a),sum(a) if a else None,mean(a) if a else None,median(a) if a else None])
        chart={'kind':'bar','title':names[y]+' · 分组均值','points':[[str(row[0]),row[4]] for row in table[1:] if row[4] is not None][:30]}
        message='按组汇总：排除空白分组，非数值和缺失不进入数值统计；图表最多显示前 30 个有效组。'
    elif action=='histogram':
        x=xspec[0];a=numbers(x)
        if not a:raise ValueError('所选列没有有效数值')
        lo,hi=min(a),max(a);bins=1 if lo==hi else min(12,max(2,round(len(a)**.5)))
        step=(hi-lo)/bins if bins>1 else 0;counts=[0]*bins
        for n in a:counts[min(bins-1,int((n-lo)/step)) if step else 0]+=1
        table=[['区间下界','区间上界','频数']]+[[lo+i*step,hi if i==bins-1 else lo+(i+1)*step,k] for i,k in enumerate(counts)]
        chart={'kind':'bar','title':names[x]+' · 频数分布','points':[[f'{row[0]:.4g}–{row[1]:.4g}',row[2]] for row in table[1:]]}
        message=f'有效 N={len(a)}；左闭右开区间，最后一组包含最大值。'
    else:
        x,y=xspec[0],yspec[0]
        if x==y:raise ValueError('请选择两个不同的列')
        a=[(u,v) for row in data if (u:=numeric(row[x])) is not None and (v:=numeric(row[y])) is not None]
        if not a:raise ValueError('没有成对有效数值')
        chart={'kind':'scatter','title':names[x]+' × '+names[y],'points':a[:1000]}
        if action=='scatter':
            table=[[names[x],names[y]]]+[list(p) for p in a]
            message=f'有效配对 N={len(a)}；预览最多 1000 点，结果表保留全部。'
        else:
            u,v=map(list,zip(*a))
            coef,p,method=correlation_test(u,v,action)
            excluded=(hi-lo+1)-len(a)
            table=[['方法','X','Y','有效配对 N','相关系数','双侧 P 值','排除行数','检验方法','配对行范围'],[action.capitalize(),names[x],names[y],len(a),coef,p,excluded,method,f'{lo}:{hi}']]
            ptext='不可计算' if p is None else ('< 1e-300' if p==0 else f'{p:.4g}')
            message=f'有效配对 N={len(a)}；排除 {excluded} 行；相关系数 '+('不可计算' if coef is None else f'{coef:.4f}')+f'；双侧 P={ptext}。{method}。相关不代表因果。'
    table=[[finite(v) if isinstance(v,float) else v for v in row] for row in table]
    if chart and any(not isfinite(p[1]) for p in chart['points']):raise ValueError('数值超出计算范围')
    return {'table':table,'chart':chart,'message':message}
