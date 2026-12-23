import unittest
import numpy as np
from scipy import stats
from scipy.optimize import minimize
from scipy.special import expit
from fastapi.testclient import TestClient
from backend.main import app
from backend.bridge import regression_demo_snapshot
from backend.regression import RegressionRequest,run_regression,cox_terms
from backend.workflow import WorkflowRequest,run_workflow

def data():
    s=regression_demo_snapshot();d=s['sheets'][s['sheetOrder'][0]]['cellData']
    return [[d[str(i)].get(str(j),{}).get('v') for j in range(8)] for i in range(241)]
V=data()
def req(model='logistic',**kw):
    d=dict(selection='A1:H241',rows=300,columns=26,values=V,model=model,outcome={'linear':'F','logistic':'B','cox':'H'}[model],event={'linear':None,'logistic':'case','cox':1}[model],time='G' if model=='cox' else '',predictors=[{'column':'E'},{'column':'C'},{'column':'D','kind':'categorical','reference':'F'}])
    return RegressionRequest(**(d|kw))
def ref_data():
    rows=[r for r in V[1:] if r[2] is not None]
    X=np.array([[x[4],x[2],float(x[3]=='M')] for x in rows]);return rows,X
class TestRegression(unittest.TestCase):
    def test_ols_against_independent_scipy(self):
        rows,X=ref_data();X=np.c_[np.ones(len(X)),X];y=np.array([r[5] for r in rows]);b=np.linalg.lstsq(X,y,rcond=None)[0]
        se=np.sqrt(np.diag(np.linalg.inv(X.T@X))*np.sum((y-X@b)**2)/(len(y)-X.shape[1]))
        res=run_regression(req('linear'))['table'][1:5]
        np.testing.assert_allclose([r[6] for r in res],b,rtol=1e-10)
        np.testing.assert_allclose([r[7] for r in res],se,rtol=1e-10)
        np.testing.assert_allclose([r[11] for r in res],2*stats.t.sf(abs(b/se),len(y)-4),rtol=1e-9)
        self.assertEqual(res[0][3:5],[235,5])
    def test_logistic_independent_optimization(self):
        rows,X=ref_data();X=np.c_[np.ones(len(X)),X];y=np.array([r[1]=='case' for r in rows],float)
        def f(b):
            eta=X@b
            return np.logaddexp(0,eta).sum()-y@eta,X.T@(expit(eta)-y)
        opt=minimize(f,np.zeros(4),jac=True,method='BFGS',options={'gtol':1e-8});b=opt.x
        p=expit(X@b);se=np.sqrt(np.diag(np.linalg.inv(X.T@((p*(1-p))[:,None]*X))))
        res=run_regression(req())['table'][1:5]
        np.testing.assert_allclose([r[6] for r in res],b,rtol=1e-5)
        np.testing.assert_allclose([r[7] for r in res],se,rtol=1e-6)
        np.testing.assert_allclose([r[8] for r in res],np.exp(b),rtol=1e-6)
        np.testing.assert_allclose([r[9] for r in res],np.exp(b-1.95996398454*se),rtol=1e-6)
        self.assertEqual(res[0][5],int(y.sum()))
    def test_cox_independent_risk_sets_breslow(self):
        rows,X=ref_data();t=np.array([r[6] for r in rows]);e=np.array([r[7] for r in rows]);times=np.unique(t[e==1])
        def terms(b):
            eta=X@b;ll=0.;sc=np.zeros(3);info=np.zeros((3,3))
            for tt in times:
                ev=(t==tt)&(e==1);risk=t>=tt;d=ev.sum();z=np.exp(eta[risk]);xr=X[risk];weighted=z/z.sum();mu=weighted@xr
                ll+=eta[ev].sum()-d*np.log(z.sum());sc+=X[ev].sum(axis=0)-d*mu
                info+=d*(xr.T@(weighted[:,None]*xr)-np.outer(mu,mu))
            return ll,sc,info
        opt=minimize(lambda b:(-terms(b)[0],-terms(b)[1]),np.zeros(3),jac=True,method='BFGS',options={'gtol':1e-8});b=opt.x
        se=np.sqrt(np.diag(np.linalg.inv(terms(b)[2])))
        res=run_regression(req('cox'))['table'][1:4]
        np.testing.assert_allclose([r[6] for r in res],b,rtol=1e-5)
        np.testing.assert_allclose([r[7] for r in res],se,rtol=1e-6)
        self.assertAlmostEqual(res[0][17],terms(b)[0],places=7)
        self.assertEqual(res[0][5],int(e.sum()));self.assertTrue(0<=res[0][15]<=1)
    def test_cox_ties_and_permutation(self):
        X=np.array([[0.],[1.],[2.],[3.]]);t=np.array([2.,2.,3.,4.]);e=np.array([1.,1.,0.,1.])
        f,_=cox_terms(X,t,e);ll,sc,info=f(np.zeros(1))
        self.assertAlmostEqual(ll,-2*np.log(4));self.assertAlmostEqual(sc[0],-2)
        self.assertAlmostEqual(info[0,0],2.5)
        f2,_=cox_terms(X[::-1],t[::-1],e[::-1]);np.testing.assert_allclose(f2(np.zeros(1))[1],sc)
    def test_ph_score_against_direct_risk_set_sums(self):
        rows,X=ref_data();t=np.array([r[6] for r in rows]);e=np.array([r[7] for r in rows]);times=np.unique(t[e==1]);d=np.array([np.sum((t==tt)&(e==1)) for tt in times])
        Z=(X-X.mean(axis=0))/X.std(axis=0);f,ph=cox_terms(Z,t,e)
        b=np.array([.3,.2,.1]);p,gp=ph(b)
        g=np.log(times);g-=np.average(g,weights=d);I=np.zeros((3,3));J=I.copy();K=I.copy();score=np.zeros(3)
        for tt,dd,gg in zip(times,d,g):
            xr=Z[t>=tt];weight=np.exp(xr@b);weight/=weight.sum();mu=weight@xr
            cov=xr.T@(weight[:,None]*xr)-np.outer(mu,mu)
            I+=dd*cov;J+=dd*gg*cov;K+=dd*gg*gg*cov
            score+=gg*(Z[(t==tt)&(e==1)].sum(axis=0)-dd*mu)
        efficient=K-J.T@np.linalg.solve(I,J)
        np.testing.assert_allclose(p,stats.chi2.sf(score**2/np.diag(efficient),1),rtol=1e-10)
        self.assertAlmostEqual(gp,stats.chi2.sf(score@np.linalg.solve(efficient,score),3),places=10)
    def test_explicit_event_and_reference(self):
        with self.assertRaisesRegex(ValueError,'事件'):run_regression(req(event=None))
        with self.assertRaisesRegex(ValueError,'参考'):run_regression(req(predictors=[{'column':'D','kind':'categorical'}]))
        a=run_regression(req())['table'][2];b=run_regression(req(event='healthy'))['table'][2]
        self.assertAlmostEqual(a[8]*b[8],1,places=7)
        reverse=run_regression(req(predictors=[{'column':'E'},{'column':'C'},{'column':'D','kind':'categorical','reference':'M'}]))['table'][4]
        original=run_regression(req())['table'][4]
        self.assertAlmostEqual(reverse[8]*original[8],1,places=7)
    def test_separation(self):
        for x in [[0,0,0,1,2,2],[0,1,1,1,1,2]]:
            v=[['y','x']]+[[int(i>=3),z] for i,z in enumerate(x)]
            with self.assertRaisesRegex(ValueError,'分离'):run_regression(req(selection='A1:B7',values=v,outcome='A',event=1,predictors=[{'column':'B'}]))
    def test_singular(self):
        v=[r+[r[4]] for r in V];v[0][-1]='duplicate'
        with self.assertRaisesRegex(ValueError,'共线'):run_regression(req(selection='A1:I241',values=v,predictors=[{'column':'E'},{'column':'I'}]))
    def test_time_invalid(self):
        v=[r[:] for r in V];v[1][6]=0
        with self.assertRaisesRegex(ValueError,'正数'):run_regression(req('cox',values=v))
    def test_univariate_and_missing(self):
        r=run_regression(req(mode='univariate'));rows=[z for z in r['table'][1:] if z[1]=='截距']
        self.assertEqual([x[3] for x in rows],[240,235,240])
        self.assertEqual(len(r['chart']['points']),3)
    def test_workflow(self):
        q=WorkflowRequest(selection='A1:H241',rows=300,columns=26,values=V,instruction='Logistic 回归 结局 disease 事件 case 连续 OMWI|age 分类 gender=F，并绘制森林图')
        result=run_workflow(q);self.assertEqual(result['source'],'rules')
        self.assertEqual(result['analyses'][0]['table'],run_regression(req())['table'])
        self.assertEqual(result['final_rows'],240)
    def test_api(self):
        res=TestClient(app).post('/api/regression/run',json=req('cox').model_dump());self.assertEqual(res.status_code,200)
        res=TestClient(app).post('/api/regression/run',json=req(event=None).model_dump());self.assertEqual(res.status_code,400)
