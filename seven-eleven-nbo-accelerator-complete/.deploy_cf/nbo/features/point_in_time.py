import pandas as pd
def latest_before(decisions,history,entity_keys,decision_time='exposed_at',feature_time='feature_timestamp'):
 left=decisions.sort_values(decision_time);right=history.sort_values(feature_time);return pd.merge_asof(left,right,left_on=decision_time,right_on=feature_time,by=entity_keys,direction='backward',allow_exact_matches=True)
def assert_no_leakage(df,decision_time='exposed_at',feature_columns=('feature_timestamp',)):
 for c in feature_columns:
  if c in df and (df[c]>df[decision_time]).any():raise ValueError(f'Point-in-time leakage in {c}')
