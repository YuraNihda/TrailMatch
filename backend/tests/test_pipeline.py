from src.pipeline import make_data,hard_filter,train_and_evaluate,FEATURES

def test_reproducible():
    assert make_data(100,42).equals(make_data(100,42))

def test_schema():
    df=make_data(100)
    assert all(x in df.columns for x in FEATURES+['target'])
    assert set(df.target.unique()).issubset({0,1})

def test_hard_filter():
    df=make_data(50)
    df.loc[0,'tour_price_uah']=df.loc[0,'budget_uah']+1
    assert not bool(hard_filter(df).iloc[0])

def test_training():
    df=make_data(300)
    model,report=train_and_evaluate(df)
    assert 0<=report['test_metrics']['f1']<=1
    assert len(model.predict(df[FEATURES].head()))==5
