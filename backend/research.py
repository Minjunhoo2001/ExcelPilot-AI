"""Deterministic scientific statistics. No generated code or LLM arithmetic."""
from collections import Counter,defaultdict
from math import isfinite
from typing import Literal
from statistics import mean,stdev
import warnings
import numpy as np
from scipy import stats
from pydantic import BaseModel,Field,ConfigDict
from openpyxl.utils import get_column_letter
from .agent import bounds
from .clean import Scalar,numeric,empty,key

METHODS={'welch':'Welch 独立样本 t 检验','paired_t':'配对 t 检验','mannwhitney':'Mann–Whitney U','wilcoxon':'Wilcoxon 符号秩检验','anova':'单因素 ANOVA','kruskal':'Kruskal–Wallis','chi2':'Pearson 卡方检验','fisher':'Fisher 精确检验','table1':'基线特征 Table 1','boxplot':'分组箱线图','heatmap':'相关性热图'}

class ResearchRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    selection:str=Field(max_length=40)
    rows:int=Field(ge=1,le=20000)
    columns:int=Field(ge=1,le=512)
    header:bool=True
    values:list[list[Scalar]]=Field(min_length=1,max_length=20000)
    action:Literal['welch','paired_t','mannwhitney','wilcoxon','anova','kruskal','chi2','fisher','table1','boxplot','heatmap']
    x:str=Field(default='',max_length=120)
    y:str=Field(default='',max_length=120)
    continuous:list[str]=Field(default_factory=list,max_length=30)
    categorical:list[str]=Field(default_factory=list,max_length=30)
    summary:Literal['mean','median']='median'
    correlation:Literal['pearson','spearman']='spearman'

def clean_num(v):
    if v is None:return None
    try:
        n=float(v)
        return n if isfinite(n) else None
    except (ValueError,OverflowError,TypeError):return None

def fmt(v):
    return 'NA' if v is None else f'{v:.5g}'
def label(k):
    return str(k[1]) if k[0]!='bool' else ('TRUE' if k[1] else 'FALSE')
def labels(keys):
    names=[label(k) for k in keys]
    return [f'{n} ({k[0]})' if names.count(n)>1 else n for n,k in zip(names,keys)]
def summary_text(a,mode):
    if not a:return '—'
    if mode=='mean':return f'{fmt(mean(a))} ± {fmt(stdev(a) if len(a)>1 else None)}'
    q=np.percentile(a,[25,50,75])
    return f'{fmt(float(q[1]))} [{fmt(float(q[0]))}, {fmt(float(q[2]))}]'

def numeric_test(a,method):
    # Group methods are independent observations; no automated assumption tests.
    if len(a)<2 or any(len(v)<2 for v in a):return None,None,'每组至少 2 个有效数值'
    if method in {'welch','mannwhitney'} and len(a)!=2:raise ValueError('该方法要求恰好两个非空组')
    if all(v==a[0][0] for row in a for v in row):return None,None,'所有观测相同，检验不可计算'
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore',RuntimeWarning)
            if method=='welch':r=stats.ttest_ind(*a,equal_var=False)
            elif method=='mannwhitney':r=stats.mannwhitneyu(*a,alternative='two-sided',method='asymptotic')
            elif method=='anova':r=stats.f_oneway(*a)
            elif method=='kruskal':r=stats.kruskal(*a)
            else:raise ValueError('不支持的数值检验')
        statistic,p=clean_num(r.statistic),clean_num(r.pvalue)
        return (statistic,p,'有效') if statistic is not None and p is not None else (None,None,'方差退化或统计量非有限')
    except ValueError as e:return None,None,str(e)[:100]

def categorical_test(matrix,method):
    arr=np.array(matrix,dtype=int)
    if arr.ndim!=2 or arr.shape[0]<2 or arr.shape[1]<2 or np.any(arr.sum(axis=0)==0) or np.any(arr.sum(axis=1)==0):
        return None,None,'不可计算：至少两个非空行列水平'
    if method=='fisher' and arr.shape!=(2,2):raise ValueError('Fisher 精确检验仅支持 2×2 列联表')
    stat,p,dof,expected=stats.chi2_contingency(arr,correction=False)
    sparse=bool(np.any(expected<5))
    if method=='fisher' or (method=='auto' and sparse and arr.shape==(2,2)):
        r=stats.fisher_exact(arr,alternative='two-sided')
        return clean_num(r.statistic),clean_num(r.pvalue),'Fisher 双侧（统计量为 OR）'
    if method=='auto' and sparse:
        return None,None,'期望频数 <5，非 2×2；暂不自动计算 P'
    return clean_num(stat),clean_num(p),'Pearson 卡方（不作 Yates 校正）'+('；存在期望频数 <5，近似 P 谨慎解释' if sparse else '')

def analyze_research(req):
    c,r,c2,r2=bounds(req.selection,req.rows,req.columns);w,h=c2-c+1,r2-r+1
    if w*h>200000 or len(req.values)!=h or any(len(row)!=w for row in req.values):raise ValueError('数据区域不匹配或超过 200,000 格')
    if any(isinstance(v,float) and not isfinite(v) for row in req.values for v in row):raise ValueError('存在非有限数据')
    names=[str(req.values[0][j]).strip() if req.header and not empty(req.values[0][j]) else get_column_letter(c+j) for j in range(w)]
    data=[row for row in req.values[int(req.header):] if not all(empty(v) for v in row)]
    if not data:raise ValueError('无有效记录')
    def locate(s):
        v=s.strip();col=v.upper().removesuffix('列').strip()
        matches=[j for j in range(w) if get_column_letter(c+j)==col]
        if not matches:matches=[j for j in range(w) if names[j].casefold()==v.casefold()]
        if len(matches)!=1:raise ValueError(f'无法识别唯一列“{s}”，请使用列字母或唯一表头')
        return matches[0]
    a=req.action;n=len(data);chart=None
    def groups(x):
        d=defaultdict(list)
        for row in data:
            if not empty(row[x]):d[key(row[x])].append(row)
        if not d:raise ValueError('没有有效分组')
        if len(d)>20:raise ValueError('分组水平超过 20 个；请确认分组列不是样本 ID')
        return d
    if a=='heatmap':
        idx=[locate(v) for v in req.continuous]
        if not 2<=len(idx)<=12 or len(set(idx))!=len(idx):raise ValueError('热图需要 2–12 个不同数值列')
        names2=[get_column_letter(c+j)+' · '+names[j] for j in idx];matrix=[];counts=[]
        table=[['变量 X','变量 Y','有效配对 N','相关系数','方法']]
        for x in idx:
            line=[];ns=[]
            for y in idx:
                pairs=[(u,v) for row in data if (u:=numeric(row[x])) is not None and (v:=numeric(row[y])) is not None]
                coef=None
                if len(pairs)>=2:
                    u,v=zip(*pairs)
                    if len(set(u))>1 and len(set(v))>1:coef=clean_num(stats.pearsonr(u,v).statistic if req.correlation=='pearson' else stats.spearmanr(u,v).statistic)
                line.append(coef);ns.append(len(pairs));table.append([get_column_letter(c+x)+' · '+names[x],get_column_letter(c+y)+' · '+names[y],len(pairs),coef,req.correlation])
            matrix.append(line);counts.append(ns)
        chart={'kind':'heatmap','title':req.correlation.capitalize()+' 相关性热图','labels':names2,'matrix':matrix,'counts':counts}
        msg='成对完整数值；各单元格 N 可不同，不计算 P 值。常数列或样本不足显示空白。'
    elif a in {'paired_t','wilcoxon'}:
        x,y=locate(req.x),locate(req.y)
        if x==y:raise ValueError('请选择不同的配对变量')
        pairs=[(u,v) for row in data if (u:=numeric(row[x])) is not None and (v:=numeric(row[y])) is not None]
        stat=p=None;note='至少 2 对有效记录'
        if len(pairs)>=2:
            u,v=zip(*pairs);diff=np.subtract(u,v)
            if a=='paired_t' and np.all(diff==diff[0]):note='差值方差为零，检验不可计算'
            elif a=='wilcoxon' and np.all(diff==0):note='所有配对差值为零，检验不可计算'
            else:
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore',RuntimeWarning)
                    out=stats.ttest_rel(u,v) if a=='paired_t' else stats.wilcoxon(u,v,alternative='two-sided',zero_method='wilcox',method='auto')
                stat,p=clean_num(out.statistic),clean_num(out.pvalue);note='有效' if stat is not None and p is not None else '不可计算'
        table=[['方法','变量 X','变量 Y','有效配对 N','排除行数','统计量','双侧 P 值','说明'],[METHODS[a],names[x],names[y],len(pairs),n-len(pairs),stat,p,note]]
        msg='按同一行配对，不按 ID 自动匹配。'+note+'；配对检验要求研究设计确为配对。'
    else:
        x=locate(req.x);g=groups(x);ks=list(g);labs=labels(ks)
        total=[len(g[k]) for k in ks];excluded=n-sum(total)
        if a=='table1':
            ci=[locate(v) for v in req.continuous];ca=[locate(v) for v in req.categorical]
            if not ci+ca or len(set(ci+ca))!=len(ci+ca) or x in ci+ca:raise ValueError('请选择不同的连续/分类变量，不能包含分组列')
            if len(ks)<2 or len(ks)>10:raise ValueError('Table 1 需要 2–10 组')
            table=[['变量','水平/统计量','总体 (N='+str(sum(total))+')']+[f'{lab} (N={nn})' for lab,nn in zip(labs,total)]+['P 值','检验/说明']]
            for j in ci:
                values=[[v for row in g[k] if (v:=numeric(row[j])) is not None] for k in ks]
                method=('welch' if len(ks)==2 else 'anova') if req.summary=='mean' else ('mannwhitney' if len(ks)==2 else 'kruskal')
                _,p,note=numeric_test(values,method)
                overall=[v for vs in values for v in vs]
                table.append([names[j],'均值 ± SD' if req.summary=='mean' else '中位数 [Q1, Q3]',summary_text(overall,req.summary),*[summary_text(v,req.summary) for v in values],p,METHODS[method]+'；'+note])
                miss=[t-len(v) for t,v in zip(total,values)]
                table.append([names[j],'缺失/非数值 n',sum(miss),*miss,None,''])
            for j in ca:
                counts=[Counter(key(row[j]) for row in g[k] if not empty(row[j])) for k in ks]
                levels=list(dict.fromkeys(v for count in counts for v in count))
                if len(levels)>30:raise ValueError(f'{names[j]} 超过 30 个分类水平，请确认变量类型')
                mat=[[count[v] for v in levels] for count in counts]
                valid=[sum(row) for row in mat];_,p,note=categorical_test(mat,'auto') if levels else (None,None,'无有效分类')
                for i,(lev,levlabel) in enumerate(zip(levels,labels(levels))):
                    nums=[count[lev] for count in counts]
                    def cell(k,d):return f'{k} ({100*k/d:.1f}%)' if d else '—'
                    table.append([names[j],levlabel,cell(sum(nums),sum(valid)),*[cell(k,d) for k,d in zip(nums,valid)],p if i==0 else None,note if i==0 else ''])
                miss=[t-v for t,v in zip(total,valid)]
                table.append([names[j],'缺失 n',sum(miss),*miss,None,note if not levels else ''])
            msg=f'纳入分组样本 {sum(total)}；排除空白分组 {excluded}。分类百分比以变量非缺失数为分母；连续变量排除非数值。P 值未作多重检验校正；方法按所选汇总方式指定，不自动验证假设。'
        else:
            y=locate(req.y)
            if x==y:raise ValueError('分组列与分析列必须不同')
            if a in {'chi2','fisher'}:
                counts=[Counter(key(row[y]) for row in g[k] if not empty(row[y])) for k in ks]
                levels=list(dict.fromkeys(v for z in counts for v in z))
                if len(levels)>30:raise ValueError('分类变量超过 30 个水平')
                if len(levels)<2 or len(ks)<2:raise ValueError('列联表需至少两个分组及两个分类水平')
                mat=[[z[v] for v in levels] for z in counts];stat,p,note=categorical_test(mat,a)
                table=[['分组',*labels(levels),'有效 N','排除数','统计量','P 值','检验/说明']]
                for i,row in enumerate(mat):table.append([labs[i],*row,sum(row),total[i]-sum(row),stat if i==0 else None,p if i==0 else None,note if i==0 else ''])
                msg=f'{note}；有效记录 {sum(map(sum,mat))}；排除 {n-sum(map(sum,mat))} 行（含空白分组）。'
            else:
                vals=[[v for row in g[k] if (v:=numeric(row[y])) is not None] for k in ks]
                if a=='boxplot':
                    table=[['组','有效 N','Q1','中位数','Q3','下须','上须','离群值个数','缺失/非数值']]
                    boxes=[]
                    for lab,v,t in zip(labs,vals,total):
                        if not v:table.append([lab,0,None,None,None,None,None,0,t]);continue
                        q1,med,q3=map(float,np.percentile(v,[25,50,75]));iqr=q3-q1
                        low=min(z for z in v if z>=q1-1.5*iqr);high=max(z for z in v if z<=q3+1.5*iqr)
                        outliers=[z for z in v if z<low or z>high]
                        table.append([lab,len(v),q1,med,q3,low,high,len(outliers),t-len(v)])
                        boxes.append({'label':lab,'q1':q1,'median':med,'q3':q3,'low':low,'high':high,'outliers':outliers[:100]})
                    if not boxes:raise ValueError('无有效数值')
                    chart={'kind':'box','title':names[y]+' · 按 '+names[x]+' 分组','boxes':boxes}
                    msg='Tukey 箱线图，1.5×IQR 须；每组最多展示100个离群点，统计表保留离群总数。'
                else:
                    if a in {'welch','mannwhitney'} and len(ks)!=2:raise ValueError('该检验要求恰好两组')
                    stat,p,note=numeric_test(vals,a)
                    table=[['组','有效 N','缺失/非数值','均值','SD','中位数 [Q1, Q3]','检验','统计量','P 值','说明']]
                    for i,v in enumerate(vals):table.append([labs[i],len(v),total[i]-len(v),mean(v) if v else None,stdev(v) if len(v)>1 else None,summary_text(v,'median'),METHODS[a] if i==0 else '',stat if i==0 else None,p if i==0 else None,note if i==0 else ''])
                    msg=f'{METHODS[a]}；有效数值 {sum(map(len,vals))}，排除 {n-sum(map(len,vals))} 行；{note}。Mann–Whitney 使用双侧渐近 P；ANOVA/Kruskal 为总体检验，不提供事后比较。'
    # All values returned as native finite JSON scalars, never NaN/Infinity.
    table=[[clean_num(v) if isinstance(v,(float,np.floating)) else v for v in row] for row in table]
    return {'table':table,'chart':chart,'message':msg}
