"""Create the README analysis graphic using the built-in synthetic demo only.

Optional showcase dependency: matplotlib. Run from the repository root:
    python -m tools.render_readme_figures
No user data, model inference or additional application runtime dependency.
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
from backend.tests.test_report import req
from backend.workflow import run_workflow

def main():
    result = run_workflow(req())
    charts = [a['chart'] for a in result['analyses'] if a.get('chart')]
    by_kind = {c['kind']: c for c in charts}
    forest, roc, km = (by_kind[k] for k in ('forest', 'roc', 'km'))
    bg, green, ink, muted, line = '#f1f6f4','#176b56','#143d35','#526b65','#d9e7e1'
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.labelcolor':muted,
                         'xtick.color':muted,'ytick.color':muted,'axes.edgecolor':line,
                         'axes.spines.top':False,'axes.spines.right':False})
    fig = plt.figure(figsize=(15.5,6.0), facecolor=bg)
    fig.text(.035,.91,'Research analysis, built in.',fontsize=28,weight='bold',color=ink)
    fig.text(.035,.845,'Actual ExcelPilot v1.0.0 results  •  Built-in synthetic cohort  •  240 records',fontsize=13,color=muted)
    specs = [(.035,.09,.295,.70),(.351,.09,.295,.70),(.667,.09,.298,.70)]
    for x,y,w,h in specs:
        fig.add_artist(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.006,rounding_size=.018',
                                    transform=fig.transFigure,zorder=-1,facecolor='white',
                                    edgecolor=line,linewidth=1.0))
    # Each page panel uses real calculated backend values. The figures are not screenshots.
    def title(index, title, sub):
        x,y,w,h=specs[index]
        fig.text(x+.02,.73,title,fontsize=17,color=ink,weight='bold')
        fig.text(x+.02,.683,sub,fontsize=10.5,color=muted)
    def axes(index, extra=0):
        x,y,w,h=specs[index]
        ax=fig.add_axes([x+.054+extra,.23,w-.085-extra,.395])
        ax.grid(axis='both',color='#e7efec',linewidth=.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0,pad=5)
        return ax
    title(0,'ROC evaluation',f'AUC {roc["auc"]:.3f}  |  95% CI {roc["lower"]:.3f}–{roc["upper"]:.3f}')
    a=axes(0)
    fpr,tpr=np.asarray(roc['points']).T
    a.plot([0,1],[0,1],ls='--',color='#a5b9b2',lw=1.3)
    a.fill_between(fpr,0,tpr,color=green,alpha=.07)
    a.plot(fpr,tpr,color=green,lw=2.2)
    a.scatter(*roc['operating'],color='#d38543',s=34,zorder=3,edgecolor='white')
    a.set(xlim=(0,1),ylim=(0,1),xlabel='False positive rate',ylabel='Sensitivity',xticks=[0,.25,.5,.75,1],yticks=[0,.25,.5,.75,1])
    fig.text(.055,.135,f'Sensitivity {roc["metrics"]["sensitivity"]:.1%}   ·   Specificity {roc["metrics"]["specificity"]:.1%}',fontsize=10.1,color=green,weight='bold')
    title(1,'Kaplan–Meier survival',f'Log-rank P = {km["p"]:.3f}  |  95% confidence bands')
    a=axes(1)
    for curve,col in zip(km['curves'],[green,'#4076ae']):
        label=curve['label'].split(' [')[0]
        t,s,lo,hi,_=np.array(curve['points']).T
        a.fill_between(t,lo,hi,step='post',color=col,alpha=.12,linewidth=0)
        a.step(t,s,where='post',color=col,lw=2,label=f'{label} (n={curve["n"]})')
        if curve['censors']:
            x,y,_=np.asarray(curve['censors']).T
            a.scatter(x,y,marker='+',c=col,s=17,lw=.8)
    a.set(xlim=(0,km['maxTime']),ylim=(0,1.02),xlabel='Follow-up time (original unit)',ylabel='Survival probability',yticks=[0,.25,.5,.75,1])
    handles, labels=a.get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower left',bbox_to_anchor=(.365,.105),ncol=2,frameon=False,fontsize=10,labelcolor=ink)
    title(2,'Logistic regression','Adjusted odds ratios  |  Wald 95% CI')
    a=axes(2,extra=.025)
    labels=['OMWI','Age','Gender (M vs F)']
    ys=np.arange(len(forest['points']))[::-1]
    for y,pt in zip(ys,forest['points']):
        a.errorbar(pt['estimate'],y,xerr=[[pt['estimate']-pt['low']],[pt['high']-pt['estimate']]],fmt='s',markersize=6,
                   color=green,elinewidth=2,capsize=4,capthick=1.4)
    a.axvline(1,ls='--',lw=1,color='#9caea8')
    a.set_xscale('log');a.set_xlim(.8,3.25);a.set_xticks([1,1.5,2,3],labels=['1','1.5','2','3'])
    a.set_yticks(ys,labels);a.set_ylim(-.65,len(ys)-.35);a.set_xlabel('Odds ratio (log scale)')
    a.grid(axis='y',color='#e7efec')
    fig.text(.687,.135,'Predictor effects with confidence intervals',fontsize=10.2,color=green,weight='bold')
    fig.text(.035,.035,'Illustrative synthetic data only — not clinical findings. Charts are rendered from calculated backend results.',fontsize=10,color=muted)
    out=Path(__file__).resolve().parents[1]/'docs'/'assets'/'research-results.png'
    out.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(out,dpi=148,facecolor=fig.get_facecolor());plt.close(fig)
    print(out)
if __name__ == '__main__':
    main()
