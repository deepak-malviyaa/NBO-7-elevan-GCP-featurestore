from dataclasses import dataclass
from pathlib import Path
import json,joblib,numpy as np
from sklearn.metrics import average_precision_score,roc_auc_score,log_loss,brier_score_loss
from .common import FEATURES,chronological_split
@dataclass
class Result: name:str;model:object;metrics:dict

def metrics(model,df):
 p=model.predict_proba(df[FEATURES])[:,1];y=df.y_offer_redeemed_7d;return {'rows':len(df),'pr_auc':float(average_precision_score(y,p)),'roc_auc':float(roc_auc_score(y,p)),'log_loss':float(log_loss(y,p)),'brier':float(brier_score_loss(y,p))}
def train_lightgbm(df):
 from lightgbm import LGBMClassifier
 tr,va,te=chronological_split(df);m=LGBMClassifier(objective='binary',n_estimators=300,learning_rate=.03,num_leaves=31,min_child_samples=40,subsample=.8,colsample_bytree=.8,reg_alpha=.1,reg_lambda=.5,class_weight='balanced',random_state=42,verbosity=-1);m.fit(tr[FEATURES],tr.y_offer_redeemed_7d);return Result('lightgbm',m,{'validation':metrics(m,va),'test':metrics(m,te)})
def train_xgboost(df):
 from xgboost import XGBClassifier
 tr,va,te=chronological_split(df);pos=max(1,int(tr.y_offer_redeemed_7d.sum()));neg=len(tr)-pos;m=XGBClassifier(objective='binary:logistic',eval_metric='aucpr',n_estimators=300,learning_rate=.03,max_depth=6,min_child_weight=5,subsample=.8,colsample_bytree=.8,reg_alpha=.1,reg_lambda=1,scale_pos_weight=neg/pos,random_state=42,tree_method='hist');m.fit(tr[FEATURES],tr.y_offer_redeemed_7d);return Result('xgboost',m,{'validation':metrics(m,va),'test':metrics(m,te)})
def save(result,out):
 p=Path(out)/result.name;p.mkdir(parents=True,exist_ok=True);joblib.dump(result.model,p/'model.joblib');
 if result.name=='lightgbm':result.model.booster_.save_model(str(p/'model.txt'))
 else:result.model.save_model(p/'model.json')
 (p/'metrics.json').write_text(json.dumps(result.metrics,indent=2));(p/'feature_manifest.json').write_text(json.dumps({'model_name':result.name,'version':'1.0.0','features':FEATURES,'target':'y_offer_redeemed_7d'},indent=2))
