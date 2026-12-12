#include "sierrachart.h"
#include <cmath>

SCDLLName("Metrics Outlier Marker V2")

// =====================================================================
// Metrics Outlier Marker V2
// Add this as its own study on the main price chart region (separate
// from the Metrics Grid Table study - a study's GraphDrawType applies
// to the whole study, so a table study and a price-bar-coloring study
// can't be the same study instance).
//
// New in v2:
//   - Show Range 0 / 1 / 2 / 3 (Yes/No) - turn off the base "near mean"
//     range so you don't get a marker/color on every single bar, only
//     on the levels you actually care about.
//   - Color Candles (Yes/No) - recolors the actual candlestick bodies
//     using the same threshold/color scheme, instead of (or alongside)
//     the marker.
// =====================================================================
SCSFExport scsf_MetricsOutlierMarker_v2(SCStudyInterfaceRef sc)
{
    SCSubgraphRef Marker      = sc.Subgraph[0];
    SCSubgraphRef CandleColor = sc.Subgraph[1];

    SCInputRef StudyRef          = sc.Input[0];
    SCInputRef Threshold1        = sc.Input[1];
    SCInputRef Threshold2        = sc.Input[2];
    SCInputRef Threshold3        = sc.Input[3];
    SCInputRef ColorR3Up         = sc.Input[4];
    SCInputRef ColorR2Up         = sc.Input[5];
    SCInputRef ColorR1Up         = sc.Input[6];
    SCInputRef ColorR0Up         = sc.Input[7];
    SCInputRef ColorR0Dn         = sc.Input[8];
    SCInputRef ColorR1Dn         = sc.Input[9];
    SCInputRef ColorR2Dn         = sc.Input[10];
    SCInputRef ColorR3Dn         = sc.Input[11];
    SCInputRef StdDevMultiplier  = sc.Input[12];
    SCInputRef RollingWindowBars = sc.Input[13];
    SCInputRef MarkerOffsetTicks = sc.Input[14];
    SCInputRef EnableMarker      = sc.Input[15];
    SCInputRef EnableCandleColor = sc.Input[16];
    SCInputRef ShowRange0        = sc.Input[17];
    SCInputRef ShowRange1        = sc.Input[18];
    SCInputRef ShowRange2        = sc.Input[19];
    SCInputRef ShowRange3        = sc.Input[20];

    if (sc.SetDefaults)
    {
        sc.GraphName = "Metrics Outlier Marker V2";
        sc.StudyDescription = "Marks and/or colors bars when the referenced metric moves outside its rolling normal range, with per-range on/off toggles.";
        sc.GraphRegion = 0; // main price region
        sc.AutoLoop = 1;

        Marker.Name = "Outlier Marker";
        Marker.DrawStyle = DRAWSTYLE_POINT;
        Marker.LineWidth = 4;

        CandleColor.Name = "Candle Color";
        // If your chart uses OHLC bars instead of candlesticks, change this
        // to DRAWSTYLE_COLOR_BAR.
        CandleColor.DrawStyle = DRAWSTYLE_COLOR_BAR_CANDLE_FILL;

        StudyRef.Name = "Select Metric Indicator"; StudyRef.SetStudySubgraphValues(0, 0);

        Threshold1.Name = "Percent Compare Threshold 1"; Threshold1.SetFloat(0.25f);
        Threshold2.Name = "Percent Compare Threshold 2"; Threshold2.SetFloat(0.50f);
        Threshold3.Name = "Percent Compare Threshold 3"; Threshold3.SetFloat(0.75f);

        ColorR3Up.Name = "Range 3 Up Color (Extreme)"; ColorR3Up.SetColor(RGB(0, 255, 0));
        ColorR2Up.Name = "Range 2 Up Color";           ColorR2Up.SetColor(RGB(0, 212, 0));
        ColorR1Up.Name = "Range 1 Up Color";           ColorR1Up.SetColor(RGB(0, 170, 0));
        ColorR0Up.Name = "Range 0 Up Color";           ColorR0Up.SetColor(RGB(0, 127, 0));
        ColorR0Dn.Name = "Range 0 Down Color";         ColorR0Dn.SetColor(RGB(127, 0, 0));
        ColorR1Dn.Name = "Range 1 Down Color";         ColorR1Dn.SetColor(RGB(170, 0, 0));
        ColorR2Dn.Name = "Range 2 Down Color";         ColorR2Dn.SetColor(RGB(212, 0, 0));
        ColorR3Dn.Name = "Range 3 Down Color (Extreme)"; ColorR3Dn.SetColor(RGB(255, 0, 0));

        StdDevMultiplier.Name = "Outlier Clamp Multiplier (StdDev)";
        StdDevMultiplier.SetFloat(2.5f);

        RollingWindowBars.Name = "Rolling Window (Bars)";
        RollingWindowBars.SetInt(100);
        RollingWindowBars.SetIntLimits(5, 100000);

        MarkerOffsetTicks.Name = "Marker Offset (Ticks Above High / Below Low)";
        MarkerOffsetTicks.SetInt(2);

        EnableMarker.Name = "Show Marker";
        EnableMarker.SetYesNo(1);

        EnableCandleColor.Name = "Color Candles";
        EnableCandleColor.SetYesNo(0);

        ShowRange0.Name = "Show Range 0 (Near Mean)";
        ShowRange0.SetYesNo(0);

        ShowRange1.Name = "Show Range 1";
        ShowRange1.SetYesNo(1);

        ShowRange2.Name = "Show Range 2";
        ShowRange2.SetYesNo(1);

        ShowRange3.Name = "Show Range 3 (Extreme)";
        ShowRange3.SetYesNo(1);

        return;
    }

    SCFloatArray TargetData;
    sc.GetStudyArrayFromChartUsingID(sc.ChartNumber, StudyRef.GetStudyID(), StudyRef.GetSubgraphIndex(), TargetData);

    // Always clear this bar's outputs first, then only set them if it
    // qualifies. This matters during real-time updates: if a bar
    // qualified on an earlier tick and no longer does on a later tick
    // of the same bar, it must not stay marked/colored.
    Marker[sc.Index] = 0.0f;
    CandleColor[sc.Index] = 0.0f;

    if (TargetData.GetArraySize() == 0)
        return;

    double Value = TargetData[sc.Index];

    int WindowBars = RollingWindowBars.GetInt();
    int WindowStart = sc.Index - WindowBars + 1;
    if (WindowStart < 0) WindowStart = 0;
    int N = sc.Index - WindowStart + 1;

    double Sum = 0.0;
    for (int bar = WindowStart; bar <= sc.Index; bar++)
        Sum += TargetData[bar];
    double Mean = Sum / N;

    double VarianceSum = 0.0;
    for (int bar = WindowStart; bar <= sc.Index; bar++)
    {
        double Diff = TargetData[bar] - Mean;
        VarianceSum += Diff * Diff;
    }
    double StdDev = sqrt(VarianceSum / N);
    if (StdDev < 0.00001) StdDev = 0.00001;

    double Multiplier = StdDevMultiplier.GetFloat();
    double HighestValue = Mean + Multiplier * StdDev;
    double LowestValue  = Mean - Multiplier * StdDev;

    double NormPos; // -1..+1, 0 = at the mean, +/-1 = at the clamp boundary
    if (Value >= Mean)
        NormPos = (HighestValue > Mean) ? (Value - Mean) / (HighestValue - Mean) : 0.0;
    else
    {
        double Denom = (Mean - LowestValue) > 0.0 ? (Mean - LowestValue) : 0.00001;
        NormPos = -((Mean - Value) / Denom);
    }

    if (NormPos > 1.0) NormPos = 1.0;
    if (NormPos < -1.0) NormPos = -1.0;

    double AbsPos = fabs(NormPos);

    int Level;
    if (AbsPos >= Threshold3.GetFloat())      Level = 3;
    else if (AbsPos >= Threshold2.GetFloat()) Level = 2;
    else if (AbsPos >= Threshold1.GetFloat()) Level = 1;
    else                                       Level = 0;

    bool LevelEnabled;
    switch (Level)
    {
        case 3:  LevelEnabled = (ShowRange3.GetYesNo() != 0); break;
        case 2:  LevelEnabled = (ShowRange2.GetYesNo() != 0); break;
        case 1:  LevelEnabled = (ShowRange1.GetYesNo() != 0); break;
        default: LevelEnabled = (ShowRange0.GetYesNo() != 0); break;
    }

    if (!LevelEnabled)
        return; // leave Marker/CandleColor cleared for this bar

    COLORREF LevelColor;
    if (NormPos >= 0)
    {
        switch (Level)
        {
            case 3:  LevelColor = ColorR3Up.GetColor(); break;
            case 2:  LevelColor = ColorR2Up.GetColor(); break;
            case 1:  LevelColor = ColorR1Up.GetColor(); break;
            default: LevelColor = ColorR0Up.GetColor(); break;
        }
    }
    else
    {
        switch (Level)
        {
            case 3:  LevelColor = ColorR3Dn.GetColor(); break;
            case 2:  LevelColor = ColorR2Dn.GetColor(); break;
            case 1:  LevelColor = ColorR1Dn.GetColor(); break;
            default: LevelColor = ColorR0Dn.GetColor(); break;
        }
    }

    if (EnableMarker.GetYesNo())
    {
        int OffsetTicks = MarkerOffsetTicks.GetInt();
        float TickSize = (float)sc.TickSize;

        if (NormPos >= 0)
            Marker[sc.Index] = sc.High[sc.Index] + OffsetTicks * TickSize;
        else
            Marker[sc.Index] = sc.Low[sc.Index] - OffsetTicks * TickSize;

        Marker.DataColor[sc.Index] = LevelColor;
    }

    if (EnableCandleColor.GetYesNo())
    {
        CandleColor[sc.Index] = 1.0f; // any nonzero value colors this bar
        CandleColor.DataColor[sc.Index] = LevelColor;
    }
}