// Stand-in for Sierra Chart's sierrachart.h used ONLY by the parity test (CI has no Sierra Chart).
// Minimal stand-in for Sierra Chart's ACSIL header: only what the study uses, to compile and simulate it.
#pragma once
#include <vector>
#include <string>
#include <map>
#include <cstdio>
typedef unsigned int COLORREF;
#define RGB(r,g,b) ((COLORREF)(((unsigned)(r))|(((unsigned)(g))<<8)|(((unsigned)(b))<<16)))
#define SCDLLName(x)
#define SCSFExport extern "C" void
enum { DRAWSTYLE_POINT=1, DRAWSTYLE_COLOR_BAR_CANDLE_FILL, DRAWSTYLE_IGNORE };
enum { DRAWING_RECTANGLE_EXT_HIGHLIGHT=7 }; enum { UTAM_ADD_OR_ADJUST=1 }; enum { TOOL_DELETE_CHARTDRAWING=1 };
struct SCFloatArray { std::vector<float> v; int GetArraySize() const { return (int)v.size(); } float& operator[](int i){ if((int)v.size()<=i) v.resize(i+1,0); return v[i]; } };
struct SCColorArray { std::vector<COLORREF> v; COLORREF& operator[](int i){ if((int)v.size()<=i) v.resize(i+1,0); return v[i]; } };
struct SCSubgraph { std::string Name; int DrawStyle=0, LineWidth=1; SCFloatArray Data; SCColorArray DataColor; float& operator[](int i){ return Data[i]; } };
typedef SCSubgraph& SCSubgraphRef;
struct SCInput { std::string Name; float f=0; int i=0, idx=0, yn=0, sid=0, sg=0; COLORREF c=0;
  void SetFloat(float x){f=x;} void SetInt(int x){i=x;} void SetIntLimits(int,int){} void SetYesNo(int x){yn=x;} void SetColor(COLORREF x){c=x;}
  void SetCustomInputStrings(const char*){} void SetCustomInputIndex(int x){idx=x;} void SetStudySubgraphValues(int a,int b){sid=a;sg=b;}
  float GetFloat(){return f;} int GetInt(){return i;} int GetYesNo(){return yn;} int GetIndex(){return idx;} COLORREF GetColor(){return c;} int GetStudyID(){return sid;} int GetSubgraphIndex(){return sg;} };
typedef SCInput& SCInputRef;
struct s_UseTool { int ChartNumber,DrawingType,LineNumber,AddMethod,AddAsUserDrawnDrawing,BeginIndex,EndIndex,LineWidth,TransparencyLevel; float BeginValue,EndValue; COLORREF Color,SecondaryColor; void Clear(){ *this=s_UseTool(); } };
struct SCStudyInterface {
  int SetDefaults=0, AutoLoop=0, GraphRegion=0, Index=0, ChartNumber=1, StudyGraphInstanceID=3, LastCallToFunction=0; float TickSize=0.01f;
  std::string GraphName, StudyDescription; SCSubgraph Subgraph[8]; SCInput Input[24];
  SCFloatArray Open, High, Low, Close; std::vector<float> metric;
  std::map<int,void*> pp; std::map<int,int> pi; std::map<int,s_UseTool> drawings; int deletes=0;
  void* GetPersistentPointer(int k){ return pp[k]; } void SetPersistentPointer(int k, void* p){ pp[k]=p; } int& GetPersistentInt(int k){ return pi[k]; }
  void GetStudyArrayFromChartUsingID(int, int, int, SCFloatArray& out){ out.v = metric; }
  int UseTool(s_UseTool& t){ drawings[t.LineNumber]=t; return 1; }
  int DeleteACSChartDrawing(int, int, int line){ deletes++; drawings.erase(line); return 1; }
};
typedef SCStudyInterface& SCStudyInterfaceRef;
