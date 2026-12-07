from pathlib import Path
import os, json, hashlib, warnings, io, contextlib, sys
os.environ['MPLBACKEND']='Agg'
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.special import expit, logit
from scipy.stats import skew, shapiro
from sklearn.base import clone
from sklearn.model_selection import train_test_split, StratifiedKFold, RepeatedStratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.naive_bayes import GaussianNB
from sklearn.dummy import DummyClassifier
from sklearn.metrics import *
from sklearn.calibration import calibration_curve
import nbformat
warnings.filterwarnings('ignore', category=UserWarning)
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'.tmp/linear-models'; OUT.mkdir(parents=True,exist_ok=True)
FIG=OUT/'figures'; FIG.mkdir(exist_ok=True)
plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':10,'text.color':'black','axes.labelcolor':'black','xtick.color':'black','ytick.color':'black','figure.dpi':160,'savefig.dpi':240,'axes.spines.top':False,'axes.spines.right':False})
COL=['#AFCBDF','#F3BAC4','#BBDCCB','#D3C3E3','#F5D4AA']
df=pd.read_csv(ROOT/'data/heart.csv')
features=['age','sex','cp','trestbps','chol','fbs','restecg','thalach','exang','oldpeak','slope','ca','thal']
num=['age','trestbps','chol','thalach','oldpeak']; cat=[c for c in features if c not in num]
X=df[features]; y=df.heart_disease_present.astype(int)
ids_dev,ids_test=train_test_split(np.arange(len(df)),test_size=.2,stratify=y,random_state=2026)
Xd=X.iloc[ids_dev].copy(); yd=y.iloc[ids_dev].copy(); Xt=X.iloc[ids_test].copy(); yt=y.iloc[ids_test].copy()
def prep(extra=False,drop=None):
 return ColumnTransformer([('num',Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())]),num+(['age_copy'] if extra else [])),('cat',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('onehot',OneHotEncoder(handle_unknown='ignore',sparse_output=False,drop=drop))]),cat)])
def pipe(model,extra=False,drop=None):return Pipeline([('pre',prep(extra,drop)),('model',clone(model))])
models={'Logistic':LogisticRegression(max_iter=3000),'LDA':LinearDiscriminantAnalysis(),'Gaussian NB':GaussianNB(),'Baseline':DummyClassifier(strategy='prior')}
cv=StratifiedKFold(5,shuffle=True,random_state=2026)
def metrics(p,yy,t=.5):
 tn,fp,fn,tp=confusion_matrix(yy,np.asarray(p)>=t,labels=[0,1]).ravel()
 return dict(AUC=roc_auc_score(yy,p),AP=average_precision_score(yy,p),Brier=brier_score_loss(yy,p),LogLoss=log_loss(yy,p,labels=[0,1]),Sensitivity=tp/(tp+fn),Specificity=tn/(tn+fp),Precision=tp/(tp+fp) if tp+fp else 0,TN=int(tn),FP=int(fp),FN=int(fn),TP=int(tp),Cost=int(5*fn+fp))
pred={k:cross_val_predict(pipe(v),Xd,yd,cv=cv,method='predict_proba')[:,1] for k,v in models.items()}
res=pd.DataFrame({k:metrics(p,yd) for k,p in pred.items()}).T
res.to_csv(OUT/'development_metrics.csv',encoding='utf-8-sig')
thresholds=pd.DataFrame([dict(threshold=t,**metrics(pred['Logistic'],yd,t)) for t in np.arange(1,10)/10]).sort_values(['Cost','threshold'])
thresholds.to_csv(OUT/'thresholds.csv',index=False)
t=float(thresholds.iloc[0].threshold)
protocol={'model':'LogisticRegression(max_iter=3000, default L2 C=1)','preprocessing':'training-fold median; mode; numeric standardization; full one-hot','features':features,'seed':2026,'split':'stratified 80/20','threshold':t,'cost':'5 FN + FP','metrics':list(res.columns),'test_bootstrap':2000,'decision':'Logistic prespecified before test; threshold from 5-fold OOF grid .1:.1:.9','data_sha256':hashlib.sha256((ROOT/'data/heart.csv').read_bytes()).hexdigest()}
(OUT/'frozen_protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
print('FROZEN',t,flush=True)
# Locked test is accessed only after the frozen protocol has been written.
fit=pipe(models['Logistic']).fit(Xd,yd)
pt=fit.predict_proba(Xt)[:,1]; test=metrics(pt,yt,t)
pd.DataFrame({'sample_id':df.iloc[ids_test].sample_id,'y':yt,'probability':pt,'prediction':(pt>=t).astype(int)}).to_csv(OUT/'locked_test_predictions.csv',index=False)
rng=np.random.default_rng(2026); bs=[]
for b in range(2000):
 ix=rng.integers(0,len(yt),len(yt))
 if len(np.unique(yt.iloc[ix]))==2:bs.append(metrics(pt[ix],yt.iloc[ix],t))
ci=pd.DataFrame(bs).quantile([.025,.975]).T
ci.columns=['lower','upper']; ci['estimate']=pd.Series(test); ci.to_csv(OUT/'test_bootstrap.csv')
print('TEST',test,flush=True)
names=fit['pre'].get_feature_names_out(); co=fit['model'].coef_[0]
coef=pd.DataFrame({'feature':names,'beta':co,'OR':np.exp(co)}); coef.to_csv(OUT/'coefficients_full_onehot.csv',index=False)
ref=pipe(models['Logistic'],drop='first').fit(Xd,yd)
rc=pd.DataFrame({'feature':ref['pre'].get_feature_names_out(),'beta':ref['model'].coef_[0]}); rc['OR']=np.exp(rc.beta); rc.to_csv(OUT/'coefficients_reference.csv',index=False)
Xdup=Xd.copy(); Xdup['age_copy']=Xd.age+rng.normal(0,.1,len(Xd))
pd_dup=cross_val_predict(pipe(models['Logistic'],True),Xdup,yd,cv=cv,method='predict_proba')[:,1]
boot=[]
for b in range(300):
 ix=rng.integers(0,len(yd),len(yd)); yy=yd.iloc[ix]
 f=pipe(models['Logistic']).fit(Xd.iloc[ix],yy); g=pipe(models['Logistic'],True).fit(Xdup.iloc[ix],yy)
 bn=dict(zip(g['pre'].get_feature_names_out(),g['model'].coef_[0]))
 boot.append([f['model'].coef_[0][0],bn['num__age'],bn['num__age_copy'],bn['num__age']+bn['num__age_copy']])
boot=np.array(boot); pd.DataFrame(boot,columns=['age_original','age_with_copy','age_copy','age_sum']).to_csv(OUT/'coefficient_bootstrap.csv',index=False)
print('BOOTSTRAP DONE',flush=True)
# Repeated CV sensitivity check: each repeat produces one out-of-fold probability per record.
repeat_rows=[]
for seed in range(2026,2031):
 for k in ['Logistic','LDA']:
  pp=cross_val_predict(pipe(models[k]),Xd,yd,cv=StratifiedKFold(5,shuffle=True,random_state=seed),method='predict_proba')[:,1]
  repeat_rows.append(dict(seed=seed,model=k,**metrics(pp,yd,t)))
rep=pd.DataFrame(repeat_rows);rep.to_csv(OUT/'repeated_cv.csv',index=False)
Z=fit['pre'].transform(Xd); q=Z.shape[1]
cov=[np.cov(Z[yd.to_numpy()==k],rowvar=False) for k in [0,1]]
covdiff=float(np.linalg.norm(cov[1]-cov[0],'fro')/np.linalg.norm((cov[1]+cov[0])/2,'fro'))
diag=[]
for k in [0,1]:
 for col in num:
  a=Xd.loc[yd==k,col].dropna(); w,pv=shapiro(a)
  diag.append(dict(group=k,variable=col,n=len(a),skew=skew(a,bias=False),W=w,p=pv))
diag=pd.DataFrame(diag);diag.to_csv(OUT/'normality_diagnostics.csv',index=False)
# Prespecified monotone stress transform oldpeak -> exp(min(oldpeak,6)), no fitted global quantities.
stress=Xd.copy(); stress['oldpeak']=np.exp(stress.oldpeak.clip(upper=6))
stressrows=[]
for k in ['Logistic','LDA']:
 pp=cross_val_predict(pipe(models[k]),stress,yd,cv=cv,method='predict_proba')[:,1]
 stressrows.append(dict(model=k,**metrics(pp,yd,t)))
stressres=pd.DataFrame(stressrows).set_index('model');stressres.to_csv(OUT/'skew_stress.csv')
audit=pd.DataFrame({'variable':df.columns,'dtype':df.dtypes.astype(str).values,'missing':df.isna().sum().values,'unique':df.nunique().values});audit.to_csv(OUT/'data_audit.csv',index=False,encoding='utf-8-sig')
summary=dict(n=len(df),positive=int(y.sum()),dev_positive=int(yd.sum()),test_positive=int(yt.sum()),q=q,reference_q=len(rc),missing=int(df.isna().sum().sum()),covariance_relative_difference=covdiff,rank=int(np.linalg.matrix_rank(Z-Z.mean(0))),duplicate_metrics=metrics(pd_dup,yd,t),duplicate_prediction_correlation=float(np.corrcoef(pred['Logistic'],pd_dup)[0,1]),test=test,threshold=t)
(OUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
def save(name):plt.tight_layout();plt.savefig(FIG/(name+'.png'),bbox_inches='tight',facecolor='white');plt.close()
fig,ax=plt.subplots(1,2,figsize=(9,3.2));
ax[0].bar(['阴性','阳性'],[(y==0).sum(),y.sum()],color=COL[:2],edgecolor='black',lw=.5);ax[0].set_ylabel('记录数');ax[0].set_title('A 结局分布')
miss=df.isna().sum();miss=miss[miss>0].sort_values();ax[1].barh(miss.index,miss.values,color=COL[2],edgecolor='black',lw=.5);ax[1].set_xlabel('缺失记录数');ax[1].set_title('B 实际缺失情况');save('01_audit')
fig,ax=plt.subplots(1,2,figsize=(9,3.3));z=np.linspace(-6,6,200);ax[0].plot(z,expit(z),color=COL[0],lw=3);ax[0].axhline(t,color='black',ls=':',label=f'冻结阈值 {t:.1f}');ax[0].set(xlabel='线性评分 z',ylabel='P(Y=1|X)',title='A Sigmoid 与行动阈值');ax[0].legend()
ds=np.arange(1,41);ax[1].plot(ds,ds+1,label='Logistic',color=COL[0],lw=2);ax[1].plot(ds,2*ds+ds*(ds+1)/2+1,label='LDA',color=COL[1],lw=2);ax[1].axvline(q,color='black',ls=':');ax[1].set(xlabel='编码维度 d',ylabel='名义参数数',title='B 参数量随维度增长');ax[1].legend();save('02_principles')
fig,ax=plt.subplots(1,2,figsize=(9,3.5))
for j,(k,p) in enumerate(pred.items()):
 fpr,tpr,_=roc_curve(yd,p);ax[0].plot(fpr,tpr,color=COL[j],lw=2,label=f'{k} {res.loc[k,"AUC"]:.3f}')
 prec,rec,_=precision_recall_curve(yd,p);ax[1].plot(rec,prec,color=COL[j],lw=2,label=f'{k} AP {res.loc[k,"AP"]:.3f}')
ax[0].plot([0,1],[0,1],'k:',lw=1);ax[0].set(xlabel='1 − specificity',ylabel='Sensitivity',title='A 开发集折外 ROC');ax[1].set(xlabel='Recall',ylabel='Precision',title='B 开发集折外 PR');ax[0].legend(fontsize=8);ax[1].legend(fontsize=8);save('03_discrimination')
fig,ax=plt.subplots(1,2,figsize=(9,3.4))
for j,(k,p) in enumerate(pred.items()):
 a,b=calibration_curve(yd,p,n_bins=5,strategy='quantile');ax[0].plot(b,a,'o-',color=COL[j],label=k)
ax[0].plot([0,1],[0,1],'k:',lw=1);ax[0].set(xlabel='分箱平均预测概率',ylabel='实际阳性比例',title='A 五分位校准图');ax[0].legend(fontsize=8)
res[['Brier','LogLoss']].plot.bar(ax=ax[1],color=COL[:2],rot=15,edgecolor='black',linewidth=.4);ax[1].set(title='B 概率误差 越小越好',xlabel='');save('04_calibration')
th=thresholds.sort_values('threshold');fig,ax=plt.subplots(1,2,figsize=(9,3.2));ax[0].plot(th.threshold,th.Cost,'o-',color=COL[0],lw=2);ax[0].axvline(t,color='black',ls=':');ax[0].set(xlabel='概率阈值',ylabel='5 FN + FP',title='A 开发集阈值选择');ax[1].plot(th.threshold,th.FN,'o-',color=COL[1],label='FN');ax[1].plot(th.threshold,th.FP,'o-',color=COL[2],label='FP');ax[1].set(xlabel='概率阈值',ylabel='记录数',title='B 两类错误的权衡');ax[1].legend();save('05_threshold')
fig,ax=plt.subplots(1,2,figsize=(9,3.3))
for a,yy,p,title in [(ax[0],yd,pred['Logistic'],'A 开发集折外'),(ax[1],yt,pt,'B 冻结后测试集')]:
 cm=confusion_matrix(yy,p>=t);a.imshow(cm,cmap=__import__('matplotlib').colors.LinearSegmentedColormap.from_list('pastel',['white',COL[0]]))
 for i in range(2):
  for j in range(2):a.text(j,i,str(cm[i,j]),ha='center',va='center',fontsize=17,color='black')
 a.set(xticks=[0,1],yticks=[0,1],xticklabels=['预测阴性','预测阳性'],yticklabels=['实际阴性','实际阳性'],title=title)
save('06_confusion')
fig,ax=plt.subplots(1,2,figsize=(9,3.4));bp=ax[0].boxplot(boot, tick_labels=['原年龄','加入副本后年龄','年龄副本','两项之和'],patch_artist=True,showfliers=False)
for patch,c in zip(bp['boxes'],COL):patch.set_facecolor(c)
ax[0].axhline(0,color='black',ls=':',lw=1);ax[0].tick_params(axis='x',labelrotation=20);ax[0].set(title='A 300 次 bootstrap 系数',ylabel='标准化系数');ax[1].scatter(pred['Logistic'],pd_dup,s=12,color=COL[2],edgecolors='black',linewidths=.2);ax[1].plot([0,1],[0,1],'k:',lw=1);ax[1].set(xlabel='原模型折外概率',ylabel='加入副本后折外概率',title='B 预测一致性');save('07_stability')
fig,ax=plt.subplots(1,2,figsize=(9,3.3))
for k in [0,1]:ax[0].hist(Xd.loc[yd==k,'oldpeak'].dropna(),bins=12,alpha=.65,color=COL[k],label=f'Y={k}',edgecolor='white')
ax[0].set(xlabel='oldpeak',ylabel='频数',title='A 类内分布及偏态');ax[0].legend()
ix=np.arange(2);ax[1].bar(ix-.18,res.loc[['Logistic','LDA'],'Brier'],width=.35,color=COL[0],label='原数据');ax[1].bar(ix+.18,stressres.Brier,width=.35,color=COL[1],label='偏态压力');ax[1].set(xticks=ix,xticklabels=['Logistic','LDA'],ylabel='Brier',title='B 固定变换的压力测试');ax[1].legend();save('08_assumptions')
sel=rc.reindex(rc.beta.abs().sort_values().index).tail(10);fig,ax=plt.subplots(figsize=(8,3.7));ax.barh(sel.feature,sel.beta,color=[COL[0] if b>=0 else COL[1] for b in sel.beta],edgecolor='black',lw=.3);ax.axvline(0,color='black',lw=.6);ax.set(xlabel='L2 Logistic 系数',title='参照编码下绝对系数最大的十项');save('09_coefficients')
# Preserve executable notebook and capture original notebook outputs as additional provenance.
original=nbformat.read(ROOT/'notebooks/linear-models-lab.ipynb',as_version=4); ns={}; execution=0
for cell in original.cells:
 if cell.cell_type!='code':continue
 execution+=1;source=cell.source
 source=source.replace("DATA=Path('..')/'data'/'heart.csv'",f'DATA=Path({str(ROOT / "data/heart.csv")!r})')
 source=source.replace('OPEN_LOCKED_TEST=False','OPEN_LOCKED_TEST=True')
 output=io.StringIO()
 with contextlib.redirect_stdout(output):exec(compile(source,'original-notebook','exec'),ns)
 cell.execution_count=execution;cell.outputs=[]
 if output.getvalue():cell.outputs.append(nbformat.v4.new_output('stream',name='stdout',text=output.getvalue()))
 for name in ['results','thresholds','coef_table']:
  if source.rstrip().endswith(name) or (name=='coef_table' and 'coef_table.head(10)' in source):
   cell.outputs.append(nbformat.v4.new_output('display_data',data={'text/plain':ns[name].to_string()}))
 cell.source=source
nbformat.write(original,ROOT/'notebooks/linear-models-lab-completed.ipynb')
nb=nbformat.v4.new_notebook(cells=[nbformat.v4.new_markdown_cell('# 第八讲补充实验\n原始 Notebook 的缺失诊断、重复交叉验证、近重复变量、bootstrap 和偏态实验。冻结后测试已获准。'),nbformat.v4.new_code_cell("from pathlib import Path\nexec((Path.cwd().parent / 'run_assignment8.py').read_text(encoding='utf-8'))")]);nbformat.write(nb,ROOT/'notebooks/assignment8-supplement.ipynb')
print(res.to_string());print(summary)
