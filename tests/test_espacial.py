import numpy as np
import pandas as pd
from shapely.geometry import box,mapping
from espacial import grid_data,kde_grid,spatial_stats,clusters,bh,grid_geojson

def test_metric_grid_and_stats():
    g=mapping(box(-101.40,20.60,-101.35,20.65));x=pd.DataFrame({'lon':[-101.39]*10+[-101.36]*4,'lat':[20.61]*10+[20.64]*4});hist,cells,origin,inv=grid_data(x,g,1000);assert hist.sum()==len(x)==sum(r[2] for r in cells);assert any(r[2]==0 for r in cells)
    density=kde_grid(hist,1000,1000);assert density.shape==hist.shape and density.min()>=0 and density.max()>0
    I,p,t=spatial_stats(cells,199);I2,p2,t2=spatial_stats(cells,199);assert I==I2 and p==p2 and 0<p<=1;pd.testing.assert_frame_equal(t,t2);assert t['q_Gi_BH'].dropna().between(0,1).all();assert len(grid_geojson(cells,inv,t)['features'])==len(cells)
    labels=clusters(x,g,100,3);assert len(set(labels))==2
    assert np.allclose(bh([.01,.04,.03]),[.03,.04,.04])
