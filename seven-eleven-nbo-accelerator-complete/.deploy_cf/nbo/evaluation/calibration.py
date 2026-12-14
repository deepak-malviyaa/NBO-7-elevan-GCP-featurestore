import numpy as np
def expected_calibration_error(y,p,bins=10):
 edges=np.linspace(0,1,bins+1);total=len(y);ece=0.0
 for i in range(bins):
  mask=(p>=edges[i])&(p<(edges[i+1] if i<bins-1 else edges[i+1]+1e-12))
  if mask.any():ece+=mask.mean()*abs(float(np.mean(y[mask]))-float(np.mean(p[mask])))
 return float(ece)
