# KFP/Vertex AI Pipeline skeleton. Components are intentionally thin wrappers around reusable modules.
def pipeline_spec():
 return ['validate_sources','build_feature_snapshots','build_point_in_time_training','train_lightgbm','train_xgboost','evaluate_models','select_champion','register_models','deploy_champion','smoke_test']
