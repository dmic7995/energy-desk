#include "sierrachart.h"
#include <cmath>
#include <vector>

SCDLLName("Metrics Outlier Zones V3")

// =====================================================================
// Metrics Outlier Zones V3  (built on Metrics Outlier Marker V2)
//
// Put it on the main price region and point "Select Metric Indicator" at
// the delta series, e.g. Up/Down Volume Difference Bars (ID 454), Close.
//
// For each CLOSED bar it scores the metric against its rolling window:
//   z   = (value - mean) / sd              over the last N bars
//   pos = z / clamp, limited to -1..+1     (same as V2's "percent compare")
// With clamp 2: pos >= 0.50 means z >= 1.0, pos >= 0.75 means z >= 1.5.
//
// New in v3:
//   - Draws an EXTENDING RECTANGLE over the bar for every push at or above
//     Zone Threshold A (default 0.50) and a stronger one at or above
//     Zone Threshold B (default 0.75). Buying pushes (pos > 0) and selling
//     pushes (pos < 0) get their own colors.
//   - Erases a rectangle once price passes through it:
//       buying-push zone: price goes below the zone's low
//       selling-push zone: price goes above the zone's high
//     "Traded through" (any trade, default) or "Closed through" (a bar close).
//   - Works on closed bars only, so zones do not flicker while a bar forms.
//   - Plain export subgraphs for Write Bar and Study Data To File:
//     Signed Level (+/-1 = A, +/-2 = B, 0 = none), Norm Pos, Z Score.
//   - Optional V2-style marker and candle coloring for the same bars.
// =====================================================================

struct s_Zone
{
    int   LineNumber;
    int   BarIndex;
    float Top;
    float Bottom;
    int   Direction; // +1 buying push, -1 selling push
};

SCSFExport scsf_MetricsOutlierZones_v3(SCStudyInterfaceRef sc)
{
    SCSubgraphRef Marker      = sc.Subgraph[0];
    SCSubgraphRef CandleColor = sc.Subgraph[1];
    SCSubgraphRef SignedLevel = sc.Subgraph[2];
    SCSubgraphRef NormPosOut  = sc.Subgraph[3];
    SCSubgraphRef ZScoreOut   = sc.Subgraph[4];

    SCInputRef StudyRef          = sc.Input[0];
    SCInputRef RollingWindowBars = sc.Input[1];
    SCInputRef ClampMultiplier   = sc.Input[2];
    SCInputRef ThresholdA        = sc.Input[3];
    SCInputRef ThresholdB        = sc.Input[4];
    SCInputRef ZoneHeight        = sc.Input[5];
    SCInputRef EraseRule         = sc.Input[6];
    SCInputRef MaxZones          = sc.Input[7];
    SCInputRef Transparency      = sc.Input[8];
    SCInputRef ColorUpA          = sc.Input[9];
    SCInputRef ColorUpB          = sc.Input[10];
    SCInputRef ColorDnA          = sc.Input[11];
    SCInputRef ColorDnB          = sc.Input[12];
    SCInputRef DrawZones         = sc.Input[13];
    SCInputRef ShowMarker        = sc.Input[14];
    SCInputRef ColorCandles      = sc.Input[15];
    SCInputRef MarkerOffsetTicks = sc.Input[16];
    SCInputRef ShowTierA         = sc.Input[17];

    if (sc.SetDefaults)
    {
        sc.GraphName = "Metrics Outlier Zones V3";
        sc.StudyDescription = "Extending rectangles on outlier delta pushes (z-score of the referenced metric), erased once price passes through. Based on Metrics Outlier Marker V2.";
        sc.GraphRegion = 0;
        sc.AutoLoop = 1;

        Marker.Name = "Outlier Marker";
        Marker.DrawStyle = DRAWSTYLE_POINT;
        Marker.LineWidth = 4;

        CandleColor.Name = "Candle Color";
        CandleColor.DrawStyle = DRAWSTYLE_COLOR_BAR_CANDLE_FILL; // DRAWSTYLE_COLOR_BAR for OHLC bars

        // Export values. If Write Bar and Study Data To File leaves them out,
        // set their Draw Style to "Subgraph Name and Value Labels Only".
        SignedLevel.Name = "Signed Level";
        SignedLevel.DrawStyle = DRAWSTYLE_IGNORE;
        NormPosOut.Name = "Norm Pos";
        NormPosOut.DrawStyle = DRAWSTYLE_IGNORE;
        ZScoreOut.Name = "Z Score";
        ZScoreOut.DrawStyle = DRAWSTYLE_IGNORE;

        StudyRef.Name = "Select Metric Indicator";
        StudyRef.SetStudySubgraphValues(0, 0);

        RollingWindowBars.Name = "Rolling Window (Bars)";
        RollingWindowBars.SetInt(100);
        RollingWindowBars.SetIntLimits(5, 100000);

        ClampMultiplier.Name = "Clamp Multiplier (StdDev)";
        ClampMultiplier.SetFloat(2.0f);

        ThresholdA.Name = "Zone Threshold A (0-1)";
        ThresholdA.SetFloat(0.50f);
        ThresholdB.Name = "Zone Threshold B, stronger (0-1)";
        ThresholdB.SetFloat(0.75f);

        ZoneHeight.Name = "Zone Height";
        ZoneHeight.SetCustomInputStrings("Bar High-Low;Bar Body (Open-Close)");
        ZoneHeight.SetCustomInputIndex(0);

        EraseRule.Name = "Erase Zone When Price";
        EraseRule.SetCustomInputStrings("Trades Through;Closes Through");
        EraseRule.SetCustomInputIndex(0);

        MaxZones.Name = "Max Active Zones (oldest removed)";
        MaxZones.SetInt(60);
        MaxZones.SetIntLimits(1, 2000);

        Transparency.Name = "Zone Transparency (0-100)";
        Transparency.SetInt(70);
        Transparency.SetIntLimits(0, 100);

        ColorUpA.Name = "Buying Push Zone A Color"; ColorUpA.SetColor(RGB(0, 150, 255));
        ColorUpB.Name = "Buying Push Zone B Color"; ColorUpB.SetColor(RGB(0, 70, 255));
        ColorDnA.Name = "Selling Push Zone A Color"; ColorDnA.SetColor(RGB(255, 110, 110));
        ColorDnB.Name = "Selling Push Zone B Color"; ColorDnB.SetColor(RGB(220, 0, 0));

        DrawZones.Name = "Draw Zones";
        DrawZones.SetYesNo(1);
        ShowTierA.Name = "Show Threshold A Zones (No = only B)";
        ShowTierA.SetYesNo(1);
        ShowMarker.Name = "Show Marker";
        ShowMarker.SetYesNo(0);
        ColorCandles.Name = "Color Candles";
        ColorCandles.SetYesNo(0);
        MarkerOffsetTicks.Name = "Marker Offset (Ticks)";
        MarkerOffsetTicks.SetInt(2);
        return;
    }

    // ---- persistent state: active zones, next line number, last processed bar
    std::vector<s_Zone>* Zones = (std::vector<s_Zone>*)sc.GetPersistentPointer(1);
    int& NextLine      = sc.GetPersistentInt(1);
    int& LastProcessed = sc.GetPersistentInt(2);

    if (sc.LastCallToFunction)
    {
        if (Zones != NULL)
        {
            for (size_t i = 0; i < Zones->size(); i++)
                sc.DeleteACSChartDrawing(sc.ChartNumber, TOOL_DELETE_CHARTDRAWING, (*Zones)[i].LineNumber);
            delete Zones;
            sc.SetPersistentPointer(1, NULL);
        }
        return;
    }

    if (Zones == NULL)
    {
        Zones = new std::vector<s_Zone>;
        sc.SetPersistentPointer(1, Zones);
    }

    // full recalculation: start over
    if (sc.Index == 0)
    {
        for (size_t i = 0; i < Zones->size(); i++)
            sc.DeleteACSChartDrawing(sc.ChartNumber, TOOL_DELETE_CHARTDRAWING, (*Zones)[i].LineNumber);
        Zones->clear();
        NextLine = 0;
        LastProcessed = -1;
    }

    const int LineBase = 81000000 + (sc.StudyGraphInstanceID % 1000) * 10000;
    const bool CloseRule = (EraseRule.GetIndex() == 1);

    // ---- 1. score the last CLOSED bar once (sc.Index - 1 while bar sc.Index forms) and add its zone
    do {
    int Bar = sc.Index - 1;
    if (Bar < 0 || Bar <= LastProcessed)
        break;
    LastProcessed = Bar;

    SCFloatArray TargetData;
    sc.GetStudyArrayFromChartUsingID(sc.ChartNumber, StudyRef.GetStudyID(), StudyRef.GetSubgraphIndex(), TargetData);
    if (TargetData.GetArraySize() <= Bar)
        break;

    Marker[Bar] = 0.0f;
    CandleColor[Bar] = 0.0f;
    SignedLevel[Bar] = 0.0f;

    int WindowBars = RollingWindowBars.GetInt();
    int WindowStart = Bar - WindowBars + 1;
    if (WindowStart < 0) WindowStart = 0;
    int N = Bar - WindowStart + 1;
    if (N < 5)
        break; // not enough history for a meaningful spread

    double Sum = 0.0;
    for (int b = WindowStart; b <= Bar; b++)
        Sum += TargetData[b];
    double Mean = Sum / N;
    double VarianceSum = 0.0;
    for (int b = WindowStart; b <= Bar; b++)
    {
        double D = TargetData[b] - Mean;
        VarianceSum += D * D;
    }
    double StdDev = sqrt(VarianceSum / N);
    if (StdDev < 0.00001) StdDev = 0.00001;

    double Z = (TargetData[Bar] - Mean) / StdDev;
    double Clamp = ClampMultiplier.GetFloat();
    if (Clamp <= 0.0) Clamp = 2.0;
    double Pos = Z / Clamp;
    if (Pos > 1.0) Pos = 1.0;
    if (Pos < -1.0) Pos = -1.0;
    double AbsPos = fabs(Pos);

    ZScoreOut[Bar] = (float)Z;
    NormPosOut[Bar] = (float)Pos;

    int Tier = 0;
    if (AbsPos >= ThresholdB.GetFloat()) Tier = 2;
    else if (AbsPos >= ThresholdA.GetFloat()) Tier = 1;
    if (Tier == 0)
        break;

    int Direction = (Pos >= 0.0) ? 1 : -1;
    SignedLevel[Bar] = (float)(Direction * Tier);

    if (Tier == 1 && !ShowTierA.GetYesNo())
        break;

    COLORREF ZoneColor = (Direction > 0)
        ? (Tier == 2 ? ColorUpB.GetColor() : ColorUpA.GetColor())
        : (Tier == 2 ? ColorDnB.GetColor() : ColorDnA.GetColor());

    if (ShowMarker.GetYesNo())
    {
        float Offset = MarkerOffsetTicks.GetInt() * sc.TickSize;
        Marker[Bar] = (Direction > 0) ? sc.High[Bar] + Offset : sc.Low[Bar] - Offset;
        Marker.DataColor[Bar] = ZoneColor;
    }
    if (ColorCandles.GetYesNo())
    {
        CandleColor[Bar] = 1.0f;
        CandleColor.DataColor[Bar] = ZoneColor;
    }

    if (!DrawZones.GetYesNo())
        break;

    float Top, Bottom;
    if (ZoneHeight.GetIndex() == 1)
    {
        Top = sc.Open[Bar] > sc.Close[Bar] ? sc.Open[Bar] : sc.Close[Bar];
        Bottom = sc.Open[Bar] < sc.Close[Bar] ? sc.Open[Bar] : sc.Close[Bar];
        if (Top - Bottom < sc.TickSize) { Top += sc.TickSize * 0.5f; Bottom -= sc.TickSize * 0.5f; }
    }
    else
    {
        Top = sc.High[Bar];
        Bottom = sc.Low[Bar];
    }

    // drop the oldest zone if at the limit
    while ((int)Zones->size() >= MaxZones.GetInt() && !Zones->empty())
    {
        sc.DeleteACSChartDrawing(sc.ChartNumber, TOOL_DELETE_CHARTDRAWING, Zones->front().LineNumber);
        Zones->erase(Zones->begin());
    }

    s_Zone NewZone;
    NewZone.LineNumber = LineBase + (NextLine++ % 10000);
    NewZone.BarIndex = Bar;
    NewZone.Top = Top;
    NewZone.Bottom = Bottom;
    NewZone.Direction = Direction;

    s_UseTool Tool;
    Tool.Clear();
    Tool.ChartNumber = sc.ChartNumber;
    Tool.DrawingType = DRAWING_RECTANGLE_EXT_HIGHLIGHT;
    Tool.LineNumber = NewZone.LineNumber;
    Tool.AddMethod = UTAM_ADD_OR_ADJUST;
    Tool.AddAsUserDrawnDrawing = 0;
    Tool.BeginIndex = Bar;
    Tool.EndIndex = Bar;
    Tool.BeginValue = Top;
    Tool.EndValue = Bottom;
    Tool.Color = ZoneColor;
    Tool.SecondaryColor = ZoneColor;
    Tool.LineWidth = (Tier == 2) ? 2 : 1;
    Tool.TransparencyLevel = Transparency.GetInt();
    sc.UseTool(Tool);

    Zones->push_back(NewZone);
    } while (0);

    // ---- 2. erase zones that price has passed through (after step 1, so a push passed
    //         through on the very next bar is caught during historical recalculation) (bars after the zone's own bar)
    {
        // Trades Through: the forming bar counts (a trade cannot be undone).
        // Closes Through: only closed bars count.
        int CheckIndex = CloseRule ? sc.Index - 1 : sc.Index;
        if (CheckIndex >= 0)
        {
            for (size_t i = 0; i < Zones->size(); )
            {
                const s_Zone& Z = (*Zones)[i];
                bool Through = false;
                if (CheckIndex > Z.BarIndex)
                {
                    float PriceLow  = CloseRule ? sc.Close[CheckIndex] : sc.Low[CheckIndex];
                    float PriceHigh = CloseRule ? sc.Close[CheckIndex] : sc.High[CheckIndex];
                    if (Z.Direction > 0 && PriceLow < Z.Bottom)
                        Through = true;
                    else if (Z.Direction < 0 && PriceHigh > Z.Top)
                        Through = true;
                }
                if (Through)
                {
                    sc.DeleteACSChartDrawing(sc.ChartNumber, TOOL_DELETE_CHARTDRAWING, Z.LineNumber);
                    Zones->erase(Zones->begin() + i);
                }
                else
                    i++;
            }
        }
    }

}
