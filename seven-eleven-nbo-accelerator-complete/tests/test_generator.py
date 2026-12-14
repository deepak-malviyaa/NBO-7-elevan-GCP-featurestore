import yaml,pandas as pd
from pathlib import Path
from nbo.data.generator import generate
def test_generator(tmp_path):
 cfg=yaml.safe_load(Path('configs/mvp.yaml').read_text());cfg['data'].update({'customers':50,'stores':3,'products':20,'offers':10,'transactions':200,'exposures':300});p=tmp_path/'c.yaml';p.write_text(yaml.safe_dump(cfg));counts=generate(p,tmp_path/'out');assert counts['customers']==50;df=pd.read_parquet(tmp_path/'out/offer_exposures.parquet');assert set(df.y_offer_redeemed_7d.unique()).issubset({0,1});assert len(df)==300
