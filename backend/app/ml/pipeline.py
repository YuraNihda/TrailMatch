"""TrailMatch Sprint 4: reproducible synthetic compatibility classification."""
# ruff: noqa: E701, E702  -- file kept byte-identical to the Sprint 4 pipeline (apart from this line)
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import joblib

NUM = ['experience','budget_uah','desired_days','max_distance_km','group_size','tour_difficulty','tour_price_uah','tour_days','tour_distance_km','tour_elevation_m','available_seats','budget_ratio','difficulty_gap','distance_ratio','duration_gap']
CAT = ['interest','tour_category','departure_city','tour_city','overnight_preference','tour_overnight']
FEATURES = NUM + CAT


def make_data(n=6000, seed=42):
    rng = np.random.default_rng(seed)
    categories = np.array(['mountains','lakes','forests','waterfalls','culture'])
    cities = np.array(['Chernivtsi','Lviv','Ivano-Frankivsk','Kyiv'])
    experience = rng.integers(1,4,n)
    budget = rng.integers(900,8500,n)
    days = rng.integers(1,6,n)
    distance = rng.integers(5,26,n)
    group = rng.integers(1,7,n)
    interest = rng.choice(categories,n)
    city = rng.choice(cities,n)
    overnight = rng.choice(['yes','no','any'],n)
    difficulty = rng.integers(1,6,n)
    price = rng.integers(600,9000,n)
    tour_days = rng.integers(1,6,n)
    tour_distance = rng.integers(4,29,n)
    elevation = rng.integers(50,1700,n)
    seats = rng.integers(0,12,n)
    category = rng.choice(categories,n)
    tour_city = rng.choice(cities,n)
    tour_overnight = np.where(tour_days>1,'yes','no')
    df = pd.DataFrame(dict(experience=experience,budget_uah=budget,desired_days=days,max_distance_km=distance,group_size=group,interest=interest,departure_city=city,overnight_preference=overnight,tour_difficulty=difficulty,tour_price_uah=price,tour_days=tour_days,tour_distance_km=tour_distance,tour_elevation_m=elevation,available_seats=seats,tour_category=category,tour_city=tour_city,tour_overnight=tour_overnight))
    df = add_features(df)
    # Latent synthetic preference, deliberately not identical to hard filters.
    utility = (1.7*(interest==category)+0.6*(city==tour_city)+0.7*(np.abs(days-tour_days)<=1)
               +0.7*(price<=budget)+0.6*(tour_distance<=distance)
               +0.6*(difficulty<=experience+1)+0.3*(elevation<900)
               +0.5*((overnight=='any')|(overnight==tour_overnight))
               +0.6*(seats>=group)-3.1)
    prob = 1/(1+np.exp(-utility))
    df['target'] = rng.binomial(1,prob)
    return df


def add_features(df):
    df=df.copy()
    df['budget_ratio']=df['tour_price_uah']/df['budget_uah'].clip(lower=1)
    df['difficulty_gap']=df['tour_difficulty']-df['experience']
    df['distance_ratio']=df['tour_distance_km']/df['max_distance_km'].clip(lower=1)
    df['duration_gap']=(df['tour_days']-df['desired_days']).abs()
    return df


def hard_filter(df):
    """Safety/business constraints independent of ML probabilities."""
    return ((df.tour_price_uah<=df.budget_uah)&(df.available_seats>=df.group_size)&
            (df.tour_difficulty<=df.experience+1)&
            ((df.overnight_preference=='any')|(df.overnight_preference==df.tour_overnight)))


def preprocessor():
    return ColumnTransformer([
        ('numeric',Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())]),NUM),
        ('categorical',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('encode',OneHotEncoder(handle_unknown='ignore'))]),CAT)
    ])


def train_and_evaluate(df, seed=42):
    X=df[FEATURES]; y=df.target
    Xdev,Xtest,ydev,ytest=train_test_split(X,y,test_size=0.2,stratify=y,random_state=seed)
    Xtrain,Xval,ytrain,yval=train_test_split(Xdev,ydev,test_size=0.2,stratify=ydev,random_state=seed)
    models={
        'logistic_regression':LogisticRegression(max_iter=1000,class_weight='balanced',random_state=seed),
        'random_forest':RandomForestClassifier(n_estimators=100,min_samples_leaf=5,class_weight='balanced',random_state=seed,n_jobs=-1)
    }
    validation={}
    for name,model in models.items():
        pipe=Pipeline([('preprocess',preprocessor()),('model',model)])
        pipe.fit(Xtrain,ytrain)
        validation[name]=float(f1_score(yval,pipe.predict(Xval),zero_division=0))
    best=max(validation,key=validation.get)
    # Model selection is completed on validation data, before the held-out test.
    final=Pipeline([('preprocess',preprocessor()),('model',models[best])])
    final.fit(Xdev,ydev)
    p=final.predict(Xtest); proba=final.predict_proba(Xtest)[:,1]
    test_metrics={'accuracy':accuracy_score(ytest,p),'precision':precision_score(ytest,p,zero_division=0),
                  'recall':recall_score(ytest,p,zero_division=0),'f1':f1_score(ytest,p,zero_division=0),
                  'roc_auc':roc_auc_score(ytest,proba),'confusion_matrix':confusion_matrix(ytest,p).tolist()}
    return final,{'dataset_rows':len(df),'positive_rate':float(y.mean()),'train_rows':len(Xtrain),
                  'validation_rows':len(Xval),'test_rows':len(Xtest),'best_model':best,
                  'validation_f1':validation,'test_metrics':test_metrics,
                  'warning':'Synthetic-label evaluation only; not validated on real bookings.'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--rows',type=int,default=6000);parser.add_argument('--seed',type=int,default=42);parser.add_argument('--output',default='outputs');args=parser.parse_args()
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    df=make_data(args.rows,args.seed)
    df.to_csv(out/'synthetic_tours.csv',index=False)
    model,report=train_and_evaluate(df,args.seed)
    joblib.dump(model,out/'model.joblib')
    (out/'metrics.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(report,indent=2,ensure_ascii=False))

if __name__=='__main__': main()
