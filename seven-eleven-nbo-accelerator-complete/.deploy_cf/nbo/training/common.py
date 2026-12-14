FEATURES=['visit_count_30d','average_basket_value_30d','days_since_last_visit','promotion_response_rate_90d','category_affinity_30d','category_purchase_count_30d','discount_value','post_discount_margin','bundle_flag','campaign_priority','impressions_7d','clicks_30d','redemptions_90d','quantity_available']
def chronological_split(df,train_fraction=.67,validation_fraction=.17):
 d=df.sort_values('exposed_at');n=len(d);a=int(n*train_fraction);b=int(n*(train_fraction+validation_fraction));return d.iloc[:a],d.iloc[a:b],d.iloc[b:]
