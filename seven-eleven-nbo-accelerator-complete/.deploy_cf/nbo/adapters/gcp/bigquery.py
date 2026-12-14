from pathlib import Path
from google.cloud import bigquery
class BigQueryLoader:
 def __init__(self,project,dataset,location):self.client=bigquery.Client(project=project,location=location);self.project=project;self.dataset=dataset
 def load_parquet_dir(self,directory):
  for p in Path(directory).glob('*.parquet'):
   df=__import__('pandas').read_parquet(p)
   for c in df.columns:
    if c.endswith('_at') or c.endswith('_timestamp'):df[c]=__import__('pandas').to_datetime(df[c],utc=True).dt.floor('us')
   self.client.load_table_from_dataframe(df,f'{self.project}.{self.dataset}.{p.stem}',job_config=bigquery.LoadJobConfig(write_disposition='WRITE_TRUNCATE')).result()
