import pandas as pd,pytest
from nbo.features.point_in_time import assert_no_leakage
def test_leakage_detection():
 df=pd.DataFrame({'exposed_at':pd.to_datetime(['2026-01-01'],utc=True),'feature_timestamp':pd.to_datetime(['2026-01-02'],utc=True)})
 with pytest.raises(ValueError):assert_no_leakage(df)
