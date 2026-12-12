#include "../MetricsOutlierZonesV3.cpp"
#include <cstdlib>
// Deterministic synthetic bars (test data only): noisy delta with occasional pushes and drifting price.
int main(int argc, char** argv){
  int eraseClose = argc > 1 ? atoi(argv[1]) : 0;
  SCStudyInterface sc; sc.SetDefaults=1; scsf_MetricsOutlierZones_v3(sc); sc.SetDefaults=0;
  sc.Input[6].idx = eraseClose;
  int n=600; unsigned s=12345; auto rnd=[&](){ s = s*1103515245u + 12345u; return ((s>>8)&0xFFFF)/65535.0f; };
  float p=100;
  FILE* f=fopen(argc > 2 ? argv[2] : "bars.json","w"); fprintf(f,"[");
  for(int i=0;i<n;i++){
    float d=(rnd()-0.5f)*60; if(rnd()<0.04f) d*= (rnd()<0.5f? -6:6);
    float o=p; p += (rnd()-0.5f)*1.2f + d*0.004f; float h=std::max(o,p)+rnd()*0.6f, l=std::min(o,p)-rnd()*0.6f;
    sc.Open[i]=o; sc.High[i]=h; sc.Low[i]=l; sc.Close[i]=p; sc.metric.push_back(d);
    fprintf(f,"%s{\"t\":%d,\"open\":%.6f,\"high\":%.6f,\"low\":%.6f,\"close\":%.6f,\"buy\":%.6f,\"sell\":0}", i?",":"", i*300, o,h,l,p,d);
  }
  fprintf(f,"]"); fclose(f);
  for(int i=0;i<n;i++){ sc.Index=i; scsf_MetricsOutlierZones_v3(sc); }
  auto& zs=*(std::vector<s_Zone>*)sc.pp[1];
  printf("{\"zones\":["); for(size_t i=0;i<zs.size();i++) printf("%s[%d,%d,%.4f,%.4f]", i?",":"", zs[i].BarIndex, zs[i].Direction, zs[i].Bottom, zs[i].Top);
  printf("],\"level\":["); for(int i=0;i<n;i++) printf("%s%.0f", i?",":"", sc.Subgraph[2][i]); printf("]}\n");
}
