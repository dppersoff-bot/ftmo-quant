//+------------------------------------------------------------------+
//|                                          FTMO_Quant_Breakout.mq5 |
//|  Session volatility breakout + time-series momentum regime       |
//|  + FTMO risk engine (daily loss / max loss / target / news)      |
//+------------------------------------------------------------------+
#property copyright "elgrandedodo"
#property version   "1.00"
#property description "Session range breakout filtered by D1 time-series momentum, volatility-normalised sizing, FTMO guard."
#include <Trade\Trade.mqh>

enum ENUM_FTMO_MODE { FTMO_2STEP=0, FTMO_1STEP=1, FTMO_CUSTOM=2 };
enum ENUM_STRAT { STRAT_RANGE=0, STRAT_NOISE=1, STRAT_MR=2, STRAT_COMBO=3, STRAT_ORB=4, STRAT_PORT=5, STRAT_FVGN=6 };

input group "=== FTMO account ==="
input ENUM_FTMO_MODE InpMode        = FTMO_2STEP; // Account type (2-Step: 5%/10% static, 1-Step: 3%/10% trailing EOD)
input double InpInitialBalance      = 0;      // Initial balance of the challenge (0 = auto-detect at first start)
input double InpProfitTargetPct     = 10.0;   // Profit target % (10 Challenge, 5 Verification, 0 = funded/no target)
input double InpCustomDailyLossPct  = 5.0;    // [Custom] max daily loss %
input double InpCustomMaxLossPct    = 10.0;   // [Custom] max loss %
input bool   InpCustomTrailingEOD   = false;  // [Custom] max loss trails highest end-of-day balance
input double InpSafety              = 0.80;   // Fraction of FTMO limits the bot allows itself (0.8 = stops at 80%)
input int    InpResetHourServer     = 1;      // FTMO day reset in server time (midnight CE(S)T = 01:00 server)
input bool   InpGuardWholeAccount   = true;   // Guard closes ALL positions of the account (not only this EA)

input group "=== Risk ==="
input double InpRiskPct             = 0.50;   // Risk per trade, % of initial balance
input double InpDailyStopPct        = 1.50;   // Soft daily stop: no new trade once day P/L <= -x%
input double InpDailyProfitCapPct   = 3.00;   // Stop new trades once day P/L >= +x% (0 = off, helps Best Day rule)
input int    InpMaxTradesPerDay     = 3;
input int    InpMaxLossesInRow      = 2;      // Stop for the day after N consecutive losing closes
input int    InpDayLossSlots        = 2;      // Risk <= remaining daily room / N
input int    InpTotalLossSlots      = 5;      // Risk <= remaining total room / N

input group "=== Strategy ==="
input ENUM_STRAT InpStrategy        = STRAT_RANGE; // RANGE = session range breakout, NOISE = intraday momentum (noise area)
input string InpNB_Open             = "16:30";  // [NOISE] cash session open (server time)
input string InpNB_Close            = "23:00";  // [NOISE] cash session close (server time)
input string InpNB_FirstTrade       = "17:00";  // [NOISE] first decision time
input string InpNB_LastEntry        = "22:00";  // [NOISE] last entry time
input int    InpNB_CheckMin         = 30;       // [NOISE] decision every x minutes
input int    InpNB_Lookback         = 14;       // [NOISE] days used for the noise area
input double InpNB_BandMult         = 1.0;      // [NOISE] noise area multiplier
input double InpNB_HardSL_ATR       = 0.60;     // [NOISE] hard stop distance, x ATR(D1) (sizing basis)
input bool   InpNB_Long             = true;
input bool   InpNB_Short            = true;
input string InpMR_Time             = "22:50";  // [MR] daily decision time (server), just before the US cash close
input double InpMR_RSI              = 15.0;     // [MR] buy when RSI(2) on D1 is below x
input double InpMR_IBS              = 1.0;      // [MR] and (close-low)/(high-low) of the day below x (1 = off)
input double InpMR_ExitRSI          = 70.0;     // [MR] exit when RSI(2) above x
input bool   InpMR_ExitPrevHigh     = true;     // [MR] exit when price is above yesterday's high
input int    InpMR_MaxHold          = 5;        // [MR] max holding days
input double InpMR_SL_ATR           = 2.0;      // [MR] hard stop distance, x ATR(D1) (sizing basis)
input int    InpMR_TrendMA          = 200;      // [MR] only buy above the x-day average (0 = off)
input double InpMR_RiskPct          = 1.0;      // [MR] risk per trade % (loss if the hard stop is hit)
input int    InpORB_Min             = 5;        // [ORB] opening range length in minutes (multiple of 5), starts at InpNB_Open
input int    InpORB_StopMode        = 0;        // [ORB] 0 = stop at the other side of the range, 1 = stop at x ATR(D1)
input double InpORB_StopATR         = 0.10;     // [ORB] stop distance for mode 1
input double InpORB_MinStopATR      = 0.03;     // [ORB] skip if stop distance below x ATR(D1)
input bool   InpORB_Long            = true;
input bool   InpORB_Short           = true;
input double InpORB_RiskPct         = 0;        // [ORB] risk per trade % (0 = InpRiskPct)
input bool   InpPort_Noise          = true;     // [PORT] include intraday momentum
input bool   InpPort_ORB            = true;     // [PORT] include opening range breakout
input bool   InpPort_MR             = false;    // [PORT] include dip buying (swing)
input bool   InpFVG_On              = true;     // [FVGN] FVG 15 min, seance NY, filtre VWAP (valide exp03, FTMO_Quant)
input string InpFVG_Start           = "16:35";  // [FVGN] premiere cloture de bougie M15 prise en compte (serveur)
input string InpFVG_End             = "18:30";  // [FVGN] derniere cloture de bougie M15 prise en compte (serveur)
input string InpFVG_SessOpen        = "16:30";  // [FVGN] debut du VWAP de seance
input double InpFVG_MinGapATR       = 0.03;     // [FVGN] taille minimale du trou, x ATR(D1)
input double InpFVG_TargetR         = 2.0;      // [FVGN] objectif en R
input int    InpFVG_ExpiryBars      = 6;        // [FVGN] validite de l'ordre limite, en bougies M15
input int    InpFVG_MaxPerDay       = 2;        // [FVGN] signaux max par jour
input double InpFVG_RiskPct         = 1.0;      // [FVGN] risque par trade %
input bool   InpNight_On            = true;     // [FVGN] derive de nuit (achat avant cloture, revente avant ouverture)
input string InpNight_Entry         = "22:45";  // [FVGN] heure d'achat (serveur)
input string InpNight_Exit          = "16:25";  // [FVGN] heure de revente le jour de bourse suivant (serveur)
input double InpNight_StopATR       = 1.0;      // [FVGN] stop, x ATR(D1)
input double InpNight_RiskPct       = 0.5;      // [FVGN] risque par position de nuit %

input group "=== Signal ==="
input ENUM_TIMEFRAMES InpTF         = PERIOD_M5;
input bool   InpUseTrendFilter      = true;   // D1 time-series momentum regime filter
input int    InpMomFast             = 20;     // Fast momentum lookback (days)
input int    InpMomSlow             = 60;     // Slow momentum lookback (days)
input double InpBreakBufATR         = 0.02;   // Close must exceed range by x * ATR(D1)
input double InpMaxChaseATR         = 0.12;   // Skip if close already further than x * ATR(D1) beyond range
input double InpSLMinATR            = 0.12;   // Min stop distance, x ATR(D1)
input double InpSLMaxATR            = 0.30;   // Max stop distance, x ATR(D1)
input double InpMaxSpreadFracSL     = 0.10;   // Max spread as fraction of stop distance

input group "=== Session A: Asian range -> London ==="
input bool   InpA_On                = true;
input string InpA_RangeStart        = "01:00";
input string InpA_RangeEnd          = "09:00";
input string InpA_TradeEnd          = "13:00";
input double InpA_MinW              = 0.20;   // Min range width / ATR(D1)
input double InpA_MaxW              = 0.90;   // Max range width / ATR(D1)

input group "=== Session B: New York opening range ==="
input bool   InpB_On                = true;
input string InpB_RangeStart        = "16:30";
input string InpB_RangeEnd          = "17:00";
input string InpB_TradeEnd          = "19:30";
input double InpB_MinW              = 0.08;
input double InpB_MaxW              = 0.50;

input group "=== Exits ==="
input double InpPartialR            = 1.0;    // Take partial at x R
input double InpPartialFrac         = 0.50;   // Fraction closed at partial
input double InpBEOffsetR           = 0.05;   // Stop moved to entry + x R after partial
input double InpTrailATR            = 2.5;    // Chandelier trail: x ATR(M15) from extreme since entry
input double InpFinalTP_R           = 4.0;    // Hard take profit at x R
input string InpFlatTime            = "22:30";// Close everything (no overnight)
input string InpFridayFlat          = "21:00";

input group "=== News (live only, MT5 calendar) ==="
input bool   InpNewsFilter          = true;
input int    InpNewsBlockMin        = 10;     // No new entry x minutes before/after high-impact news

input group "=== Telegram ==="
input bool   InpTG_On               = false;  // Notifications Telegram (ouverture, cloture, objectif, arret)
input string InpTG_Token            = "";     // Token du bot Telegram (BotFather)
input string InpTG_Chat             = "";     // Chat ID qui recoit les messages
input string InpTG_Name             = "";     // Nom affiche dans les messages (vide = numero de compte)

input group "=== Tester ==="
input bool   InpTesterLoop          = true;   // Backtest: chain simulated challenges (rebase after pass/fail)
input int    InpLoopMaxDays         = 120;    // Backtest: challenge counted as 'unfinished' after x days
input long   InpMagic               = 26111501;

struct SSession
  {
   string name; bool enabled; int rs, re, te; double minW, maxW;
   double hi, lo; bool built, dead, longDone, shortDone;
  };

CTrade   trade;
SSession g_s[2];
int      g_hAtrD=INVALID_HANDLE, g_hAtrT=INVALID_HANDLE;
double   g_dailyPct, g_maxPct; bool g_trailing;
double   g_init=0, g_dayStartBal=0, g_maxEod=0;
long     g_dayId=-1, g_lastTradeDay=-1; datetime g_sessDay=0, g_lastBar=0, g_chalStart=0;
int      g_tradesToday=0, g_lossesRow=0, g_tradeDays=0;
bool     g_haltDay=false, g_haltAll=false, g_pendingRebase=false;
int      g_flatMin, g_friFlatMin;
int      g_nbOpen, g_nbClose, g_nbFirst, g_nbLast;
int      g_mrMin, g_hRsi=INVALID_HANDLE, g_hMa=INVALID_HANDLE;
int      g_fvgStart, g_fvgEnd, g_fvgSess, g_nightIn, g_nightOut, g_fvgCount=0;
datetime g_lastM15=0, g_fvgDay=0;
datetime g_news[]; datetime g_newsLast=0;
// tester statistics
int      g_pass=0, g_fail=0, g_timeouts=0; double g_passDaysSum=0; double g_worstDaily=0, g_worstTotal=0;
bool     g_tester=false;

string GV(string k) { return "FQB_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"_"+_Symbol+"_"+k; }
int    ParseHM(string s) { string p[]; if(StringSplit(s,':',p)!=2) return -1; return (int)StringToInteger(p[0])*60+(int)StringToInteger(p[1]); }
int    MinOfDay(datetime t) { MqlDateTime d; TimeToStruct(t,d); return d.hour*60+d.min; }
double TotalRef() { return g_trailing ? g_maxEod : g_init; }
double HardDayFloor()  { return g_dayStartBal - g_dailyPct/100.0*g_init; }
double HardTotFloor()  { return TotalRef() - g_maxPct/100.0*g_init; }
double GuardDayFloor() { return g_dayStartBal - InpSafety*g_dailyPct/100.0*g_init; }
double GuardTotFloor() { return TotalRef() - InpSafety*g_maxPct/100.0*g_init; }

string UrlEnc(string s)
  {
   uchar b[]; int n=StringToCharArray(s,b,0,WHOLE_ARRAY,CP_UTF8); string o="";
   for(int i=0;i<n-1;i++)
     {
      uchar c=b[i];
      if((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'||c=='.'||c=='~') o+=CharToString(c);
      else o+=StringFormat("%%%02X",c);
     }
   return o;
  }

void Tg(string msg)
  {
   if(!InpTG_On || MQLInfoInteger(MQL_TESTER) || InpTG_Token=="" || InpTG_Chat=="") return;
   string who=(InpTG_Name!="")?InpTG_Name:("compte "+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)));
   string body="chat_id="+UrlEnc(InpTG_Chat)+"&text="+UrlEnc("["+who+"] "+msg);
   char post[], res[]; string rh;
   StringToCharArray(body,post,0,StringLen(body));
   ResetLastError();
   int code=WebRequest("POST","https://api.telegram.org/bot"+InpTG_Token+"/sendMessage",
                       "Content-Type: application/x-www-form-urlencoded\r\n",5000,post,res,rh);
   if(code!=200)
      PrintFormat("Telegram : echec (code %d, erreur %d). Verifie le token / chat ID et que https://api.telegram.org est autorise dans Outils > Options > Expert Advisors.",code,GetLastError());
  }

string StratName(string cm)
  {
   if(StringFind(cm,"FVG")>=0)   return "FVG";
   if(StringFind(cm,"NIGHT")>=0) return "Nuit";
   if(StringFind(cm,"ORB")>=0)   return "ORB";
   if(StringFind(cm,"NOISE")>=0) return "Momentum";
   if(StringFind(cm,"MR")>=0)    return "Replis";
   return (cm=="")?"Bot":cm;
  }

void InitSession(SSession &s,string name,bool on,string a,string b,string c,double mn,double mx)
  {
   s.name=name; s.enabled=on; s.rs=ParseHM(a); s.re=ParseHM(b); s.te=ParseHM(c); s.minW=mn; s.maxW=mx;
   s.hi=0; s.lo=0; s.built=false; s.dead=false; s.longDone=false; s.shortDone=false;
  }

void SaveState()
  {
   if(g_tester) return;
   GlobalVariableSet(GV("init"),g_init); GlobalVariableSet(GV("dayStart"),g_dayStartBal);
   GlobalVariableSet(GV("maxEod"),g_maxEod); GlobalVariableSet(GV("dayId"),(double)g_dayId);
   GlobalVariableSet(GV("haltAll"),g_haltAll?1:0); GlobalVariableSet(GV("haltDay"),g_haltDay?1:0);
   GlobalVariableSet(GV("trades"),g_tradesToday); GlobalVariableSet(GV("lossRow"),g_lossesRow);
   GlobalVariableSet(GV("tradeDays"),g_tradeDays); GlobalVariableSet(GV("lastTradeDay"),(double)g_lastTradeDay);
  }

int OnInit()
  {
   g_tester=(bool)MQLInfoInteger(MQL_TESTER);
   if(InpMode==FTMO_2STEP)      { g_dailyPct=5.0; g_maxPct=10.0; g_trailing=false; }
   else if(InpMode==FTMO_1STEP) { g_dailyPct=3.0; g_maxPct=10.0; g_trailing=true; }
   else { g_dailyPct=InpCustomDailyLossPct; g_maxPct=InpCustomMaxLossPct; g_trailing=InpCustomTrailingEOD; }
   InitSession(g_s[0],"ASIA",InpA_On,InpA_RangeStart,InpA_RangeEnd,InpA_TradeEnd,InpA_MinW,InpA_MaxW);
   InitSession(g_s[1],"NYOR",InpB_On,InpB_RangeStart,InpB_RangeEnd,InpB_TradeEnd,InpB_MinW,InpB_MaxW);
   g_flatMin=ParseHM(InpFlatTime); g_friFlatMin=ParseHM(InpFridayFlat);
   g_nbOpen=ParseHM(InpNB_Open); g_nbClose=ParseHM(InpNB_Close); g_nbFirst=ParseHM(InpNB_FirstTrade); g_nbLast=ParseHM(InpNB_LastEntry);
   if(g_nbOpen<0||g_nbClose<0||g_nbFirst<0||g_nbLast<0||InpNB_CheckMin<=0) { Print("Bad NOISE time input"); return INIT_PARAMETERS_INCORRECT; }
   if(g_s[0].rs<0||g_s[0].re<0||g_s[0].te<0||g_s[1].rs<0||g_s[1].re<0||g_s[1].te<0||g_flatMin<0||g_friFlatMin<0)
     { Print("Bad time input (expected HH:MM)"); return INIT_PARAMETERS_INCORRECT; }
   g_hAtrD=iATR(_Symbol,PERIOD_D1,14); g_hAtrT=iATR(_Symbol,PERIOD_M15,14);
   if(g_hAtrD==INVALID_HANDLE||g_hAtrT==INVALID_HANDLE) return INIT_FAILED;
   g_mrMin=ParseHM(InpMR_Time); if(g_mrMin<0) return INIT_PARAMETERS_INCORRECT;
   g_fvgStart=ParseHM(InpFVG_Start); g_fvgEnd=ParseHM(InpFVG_End); g_fvgSess=ParseHM(InpFVG_SessOpen);
   g_nightIn=ParseHM(InpNight_Entry); g_nightOut=ParseHM(InpNight_Exit);
   if(g_fvgStart<0||g_fvgEnd<0||g_fvgSess<0||g_nightIn<0||g_nightOut<0) { Print("Bad FVGN time input"); return INIT_PARAMETERS_INCORRECT; }
   if(InpStrategy==STRAT_MR || InpStrategy==STRAT_COMBO || InpStrategy==STRAT_PORT)
     {
      g_hRsi=iRSI(_Symbol,PERIOD_D1,2,PRICE_CLOSE);
      if(InpMR_TrendMA>0) g_hMa=iMA(_Symbol,PERIOD_D1,InpMR_TrendMA,0,MODE_SMA,PRICE_CLOSE);
      if(g_hRsi==INVALID_HANDLE || (InpMR_TrendMA>0 && g_hMa==INVALID_HANDLE)) return INIT_FAILED;
     }
   trade.SetExpertMagicNumber(InpMagic); trade.SetDeviationInPoints(30); trade.SetTypeFillingBySymbol(_Symbol);

   double bal=AccountInfoDouble(ACCOUNT_BALANCE);
   g_init=(InpInitialBalance>0)?InpInitialBalance:bal; g_dayStartBal=bal; g_maxEod=MathMax(g_init,bal);
   g_dayId=(long)((TimeCurrent()-InpResetHourServer*3600)/86400); g_chalStart=TimeCurrent();
   if(!g_tester && GlobalVariableCheck(GV("init")))
     {
      if(InpInitialBalance<=0) g_init=GlobalVariableGet(GV("init"));
      g_maxEod=MathMax(g_init,GlobalVariableGet(GV("maxEod")));
      g_haltAll=GlobalVariableGet(GV("haltAll"))>0.5;
      g_tradeDays=(int)GlobalVariableGet(GV("tradeDays")); g_lastTradeDay=(long)GlobalVariableGet(GV("lastTradeDay"));
      if((long)GlobalVariableGet(GV("dayId"))==g_dayId)
        {
         g_dayStartBal=GlobalVariableGet(GV("dayStart")); g_haltDay=GlobalVariableGet(GV("haltDay"))>0.5;
         g_tradesToday=(int)GlobalVariableGet(GV("trades")); g_lossesRow=(int)GlobalVariableGet(GV("lossRow"));
        }
     }
   SaveState();
   PrintFormat("FTMO Quant init: initial=%.2f daily=%.1f%% max=%.1f%% trailing=%d target=%.1f%%",g_init,g_dailyPct,g_maxPct,g_trailing,InpProfitTargetPct);
   Tg(StringFormat("Bot demarre sur %s. Solde %.2f $, total challenge %+.2f %%.",_Symbol,AccountInfoDouble(ACCOUNT_BALANCE),
                   (AccountInfoDouble(ACCOUNT_BALANCE)-g_init)/g_init*100.0));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason) { Comment(""); }

bool IsOurs() { long m=PositionGetInteger(POSITION_MAGIC); return (m>=InpMagic && m<=InpMagic+4) && PositionGetString(POSITION_SYMBOL)==_Symbol; }
void DeleteFvgOrders(bool all)
  {
   for(int i=OrdersTotal()-1;i>=0;i--)
     {
      ulong tk=OrderGetTicket(i); if(tk==0) continue;
      if(OrderGetInteger(ORDER_MAGIC)!=InpMagic+3 || OrderGetString(ORDER_SYMBOL)!=_Symbol) continue;
      datetime st=(datetime)OrderGetInteger(ORDER_TIME_SETUP);
      if(all || TimeCurrent()>=st+InpFVG_ExpiryBars*900) trade.OrderDelete(tk);
     }
  }
void CloseIntraday()
  {
   DeleteFvgOrders(true);
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurs()) continue;
      long m=PositionGetInteger(POSITION_MAGIC);
      if(m!=InpMagic+1 && m!=InpMagic+4) trade.PositionClose(tk);   // replis (+1) et nuit (+4) passent la nuit
     }
  }

void CloseAll(string why,bool whole)
  {
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!whole && !IsOurs()) continue;
      trade.PositionClose(tk);
     }
   if(!g_tester || why!="flat") Print("CloseAll: ",why);
  }

double OpenRisk()
  {
   double r=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0) continue;
      double sl=PositionGetDouble(POSITION_SL), op=PositionGetDouble(POSITION_PRICE_OPEN), v=PositionGetDouble(POSITION_VOLUME), p=0;
      if(sl<=0) continue;
      ENUM_ORDER_TYPE t=(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
      if(OrderCalcProfit(t,PositionGetString(POSITION_SYMBOL),v,op,sl,p) && p<0) r+=-p;
     }
   return r;
  }

void EndChallenge(bool pass,string why)
  {
   double days=(double)(TimeCurrent()-g_chalStart)/86400.0;
   PrintFormat("CHALLENGE %s (%s) after %.1f days, equity=%.2f, trading days=%d",pass?"PASSED":"FAILED",why,days,AccountInfoDouble(ACCOUNT_EQUITY),g_tradeDays);
   if(g_tester && InpTesterLoop)
     {
      if(pass) { g_pass++; g_passDaysSum+=days; } else g_fail++;
      g_pendingRebase=true; g_haltDay=true;
     }
   else
     {
      g_haltAll=true; SaveState();
      if(!g_tester) Alert("FTMO Quant: ",pass?"profit target reached - trading stopped":"risk limit reached - trading stopped"," (",why,")");
      Tg(pass?StringFormat("OBJECTIF ATTEINT sur %s : compte a %.2f $ (%+.2f %%). Le bot s'arrete.",_Symbol,AccountInfoDouble(ACCOUNT_EQUITY),(AccountInfoDouble(ACCOUNT_EQUITY)-g_init)/g_init*100.0)
              :StringFormat("ARRET DE SECURITE sur %s (%s) : compte a %.2f $ (%+.2f %%). Le bot s'arrete pour proteger le compte.",_Symbol,why,AccountInfoDouble(ACCOUNT_EQUITY),(AccountInfoDouble(ACCOUNT_EQUITY)-g_init)/g_init*100.0));
     }
  }

void Guard()
  {
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   double dl=(g_dayStartBal-eq)/g_init*100.0; if(dl>g_worstDaily) g_worstDaily=dl;
   double tl=(TotalRef()-eq)/g_init*100.0;    if(tl>g_worstTotal) g_worstTotal=tl;
   if(g_haltAll || g_pendingRebase) return;
   if(eq<=GuardTotFloor()+0.005*g_init) { CloseAll("total loss guard",InpGuardWholeAccount); EndChallenge(false,"max loss guard"); return; }
   if(eq<=HardDayFloor())  { CloseAll("daily loss breached",InpGuardWholeAccount); EndChallenge(false,"daily loss breached"); return; }
   if(!g_haltDay && eq<=GuardDayFloor())
     {
      CloseAll("daily loss guard",InpGuardWholeAccount); g_haltDay=true; SaveState();
      Tg(StringFormat("PAUSE DU JOUR sur %s : perte du jour %.2f %%, tout est ferme, reprise demain.",_Symbol,(eq-g_dayStartBal)/g_init*100.0));
      return;
     }
   if(InpProfitTargetPct>0 && eq>=g_init*(1.0+InpProfitTargetPct/100.0)+0.0005*g_init)
     { CloseAll("target reached",InpGuardWholeAccount); EndChallenge(true,"target"); }
  }

void NewDay(long id)
  {
   double bal=AccountInfoDouble(ACCOUNT_BALANCE);
   g_dayId=id; g_dayStartBal=bal; if(bal>g_maxEod) g_maxEod=bal;
   g_tradesToday=0; g_lossesRow=0; g_haltDay=false;
   if(g_tester && InpTesterLoop)
     {
      if(!g_pendingRebase && (TimeCurrent()-g_chalStart)>(long)InpLoopMaxDays*86400) { g_timeouts++; g_pendingRebase=true; }
      if(g_pendingRebase)
        { g_init=bal; g_maxEod=bal; g_tradeDays=0; g_lastTradeDay=-1; g_chalStart=TimeCurrent(); g_pendingRebase=false; }
     }
   SaveState();
  }

void RefreshNews()
  {
   if(g_tester || !InpNewsFilter) return;
   if(TimeCurrent()-g_newsLast<1800) return;
   g_newsLast=TimeCurrent(); ArrayResize(g_news,0);
   string cur[3]; cur[0]="USD"; cur[1]=SymbolInfoString(_Symbol,SYMBOL_CURRENCY_BASE); cur[2]=SymbolInfoString(_Symbol,SYMBOL_CURRENCY_PROFIT);
   for(int c=0;c<3;c++)
     {
      if(c>0 && (cur[c]=="USD" || (c==2 && cur[2]==cur[1]))) continue;
      MqlCalendarValue v[];
      int n=CalendarValueHistory(v,TimeCurrent()-3600,TimeCurrent()+86400,NULL,cur[c]);
      for(int i=0;i<n;i++)
        {
         MqlCalendarEvent e;
         if(CalendarEventById(v[i].event_id,e) && e.importance==CALENDAR_IMPORTANCE_HIGH)
           { int k=ArraySize(g_news); ArrayResize(g_news,k+1); g_news[k]=v[i].time; }
        }
     }
  }

bool NewsBlocked()
  {
   if(g_tester || !InpNewsFilter) return false;
   datetime now=TimeCurrent();
   for(int i=ArraySize(g_news)-1;i>=0;i--)
      if(MathAbs((long)(now-g_news[i]))<=InpNewsBlockMin*60) return true;
   return false;
  }

bool CanTrade()
  {
   if(g_haltAll || g_haltDay || g_pendingRebase) return false;
   if(g_tradesToday>=InpMaxTradesPerDay || g_lossesRow>=InpMaxLossesInRow) return false;
   double dayPL=AccountInfoDouble(ACCOUNT_EQUITY)-g_dayStartBal;
   if(dayPL<=-InpDailyStopPct/100.0*g_init) return false;
   if(InpDailyProfitCapPct>0 && dayPL>=InpDailyProfitCapPct/100.0*g_init) return false;
   if(NewsBlocked()) return false;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && !g_tester) return false;
   return true;
  }

double RiskMoney(double pct)
  {
   double eq=AccountInfoDouble(ACCOUNT_EQUITY), open=OpenRisk();
   double r=g_init*pct/100.0;
   r=MathMin(r,(eq-GuardDayFloor()-open)/MathMax(1,InpDayLossSlots));
   r=MathMin(r,(eq-GuardTotFloor()-open)/MathMax(1,InpTotalLossSlots));
   return MathMax(0.0,r);
  }

int TrendScore()
  {
   if(!InpUseTrendFilter) return 0;
   double c[]; int need=InpMomSlow+1;
   int n=CopyClose(_Symbol,PERIOD_D1,1,need,c);
   if(n<need) return 0;
   double last=c[n-1]; int s=0;
   s+=(last>c[0])?1:-1;
   s+=(last>c[n-1-InpMomFast])?1:-1;
   return s;
  }

bool OpenTrade(int dir,double slDist,string tag,long magic=0,double riskPct=0)
  {
   trade.SetExpertMagicNumber(magic>0?magic:InpMagic);
   double ask=SymbolInfoDouble(_Symbol,SYMBOL_ASK), bid=SymbolInfoDouble(_Symbol,SYMBOL_BID);
   double pt=SymbolInfoDouble(_Symbol,SYMBOL_POINT); int dg=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
   if((ask-bid)>InpMaxSpreadFracSL*slDist) return false;
   if(slDist<(double)SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*pt+2*(ask-bid)) return false;
   double price=(dir>0)?ask:bid;
   double sl=NormalizeDouble(price-dir*slDist,dg), tp=NormalizeDouble(price+dir*InpFinalTP_R*slDist,dg);
   double risk=RiskMoney(riskPct>0?riskPct:InpRiskPct); if(risk<=0) return false;
   ENUM_ORDER_TYPE t=(dir>0)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double perLot=0; if(!OrderCalcProfit(t,_Symbol,1.0,price,sl,perLot)) return false;
   perLot=MathAbs(perLot); if(perLot<=0) return false;
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN), vmax=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   double lots=MathFloor(risk/perLot/step)*step;
   double margin=0;
   if(OrderCalcMargin(t,_Symbol,1.0,price,margin) && margin>0)
      lots=MathMin(lots,MathFloor(0.8*AccountInfoDouble(ACCOUNT_MARGIN_FREE)/margin/step)*step);
   lots=MathMin(lots,vmax); lots=NormalizeDouble(lots,2);
   if(lots<vmin) return false;
   bool ok=(dir>0)?trade.Buy(lots,_Symbol,0,sl,tp,tag):trade.Sell(lots,_Symbol,0,sl,tp,tag);
   if(!ok) Print("Order failed: ",trade.ResultRetcodeDescription());
   return ok;
  }

void BuildRange(SSession &s)
  {
   datetime d0=TimeCurrent()-(TimeCurrent()%86400);
   double h[],l[];
   int nh=CopyHigh(_Symbol,InpTF,d0+s.rs*60,d0+s.re*60-1,h), nl=CopyLow(_Symbol,InpTF,d0+s.rs*60,d0+s.re*60-1,l);
   int expected=(s.re-s.rs)*60/PeriodSeconds(InpTF);
   if(nh<=0 || nl<=0 || nh<expected/2) { s.dead=true; return; }
   s.hi=h[ArrayMaximum(h)]; s.lo=l[ArrayMinimum(l)]; s.built=true;
  }

void ProcessSession(SSession &s,int nowMin,double atrD,int score,double c1)
  {
   if(!s.enabled || s.dead) return;
   if(!s.built) { if(nowMin>=s.re && nowMin<s.te) BuildRange(s); if(!s.built) return; }
   if(nowMin<s.re || nowMin>=s.te) return;
   double w=s.hi-s.lo; if(atrD<=0 || w<=0) return;
   double ratio=w/atrD; if(ratio<s.minW || ratio>s.maxW) return;
   double buf=InpBreakBufATR*atrD, chase=InpMaxChaseATR*atrD, mid=(s.hi+s.lo)/2.0;
   int dir=0;
   if(!s.longDone && c1>s.hi+buf)  { if(c1>s.hi+chase) { s.longDone=true; }  else if(score>=0) dir=1; }
   if(dir==0 && !s.shortDone && c1<s.lo-buf) { if(c1<s.lo-chase) { s.shortDone=true; } else if(score<=0) dir=-1; }
   if(dir==0 || !CanTrade()) return;
   double px=(dir>0)?SymbolInfoDouble(_Symbol,SYMBOL_ASK):SymbolInfoDouble(_Symbol,SYMBOL_BID);
   double dist=MathMax(InpSLMinATR*atrD,MathMin(InpSLMaxATR*atrD,dir*(px-mid)));
   if(OpenTrade(dir,dist,"FQB_"+s.name)) { if(dir>0) s.longDone=true; else s.shortDone=true; }
  }

void ManagePositions(bool newBar)
  {
   double atrT=0; double b[]; if(newBar && CopyBuffer(g_hAtrT,0,1,1,b)==1) atrT=b[0];
   int dg=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS); double pt=SymbolInfoDouble(_Symbol,SYMBOL_POINT);
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurs()) continue;
      int dir=(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)?1:-1;
      double op=PositionGetDouble(POSITION_PRICE_OPEN), sl=PositionGetDouble(POSITION_SL), tp=PositionGetDouble(POSITION_TP), vol=PositionGetDouble(POSITION_VOLUME);
      datetime ot=(datetime)PositionGetInteger(POSITION_TIME);
      string kR="FQB_R_"+IntegerToString((long)tk), kP="FQB_P_"+IntegerToString((long)tk);
      if(!GlobalVariableCheck(kR)) { if(sl<=0) continue; GlobalVariableSet(kR,MathAbs(op-sl)); }
      double R=GlobalVariableGet(kR); if(R<=0) continue;
      double cur=(dir>0)?SymbolInfoDouble(_Symbol,SYMBOL_BID):SymbolInfoDouble(_Symbol,SYMBOL_ASK);
      double gain=dir*(cur-op);
      if(!GlobalVariableCheck(kP))
        {
         if(gain>=InpPartialR*R)
           {
            double vc=MathFloor(vol*InpPartialFrac/step)*step;
            if(vc>=vmin && vol-vc>=vmin) trade.PositionClosePartial(tk,NormalizeDouble(vc,2));
            double nsl=NormalizeDouble(op+dir*InpBEOffsetR*R,dg);
            if(dir*(nsl-sl)>0) trade.PositionModify(tk,nsl,tp);
            GlobalVariableSet(kP,1);
           }
         continue;
        }
      if(!newBar || atrT<=0) continue;
      double arr[]; double nsl=0;
      if(dir>0) { if(CopyHigh(_Symbol,InpTF,ot,TimeCurrent(),arr)<=0) continue; nsl=arr[ArrayMaximum(arr)]-InpTrailATR*atrT; }
      else      { if(CopyLow(_Symbol,InpTF,ot,TimeCurrent(),arr)<=0) continue;  nsl=arr[ArrayMinimum(arr)]+InpTrailATR*atrT; }
      nsl=NormalizeDouble(nsl,dg);
      double minGap=(double)SymbolInfoInteger(_Symbol,SYMBOL_TRADE_STOPS_LEVEL)*pt+pt;
      if(dir*(nsl-sl)>R*0.05 && dir*(cur-nsl)>minGap) trade.PositionModify(tk,nsl,tp);
     }
  }

double NoiseSigma(datetime d0,int checkMin)
  {
   double sum=0; int n=0;
   for(int back=1; back<=40 && n<InpNB_Lookback; back++)
     {
      datetime day=d0-back*86400;
      int so=iBarShift(_Symbol,PERIOD_M5,day+g_nbOpen*60,true);
      int sc=iBarShift(_Symbol,PERIOD_M5,day+checkMin*60-300,true);
      if(so<0 || sc<0) continue;
      double o=iOpen(_Symbol,PERIOD_M5,so), c=iClose(_Symbol,PERIOD_M5,sc);
      if(o<=0) continue;
      sum+=MathAbs(c/o-1.0); n++;
     }
   return (n>=MathMax(3,InpNB_Lookback/2))?sum/n:0.0;
  }

void ProcessNoise(datetime d0,int nowMin,double atrD)
  {
   if(nowMin<g_nbFirst || nowMin%InpNB_CheckMin!=0 || atrD<=0) return;
   int so=iBarShift(_Symbol,PERIOD_M5,d0+g_nbOpen*60,true); if(so<0) return;
   double o=iOpen(_Symbol,PERIOD_M5,so), pc=o;
   for(int back=1;back<=5;back++)
     {
      int s=iBarShift(_Symbol,PERIOD_M5,d0-back*86400+g_nbClose*60-300,true);
      if(s>=0) { pc=iClose(_Symbol,PERIOD_M5,s); break; }
     }
   double sig=NoiseSigma(d0,nowMin)*InpNB_BandMult; if(sig<=0) return;
   double up=MathMax(o,pc)*(1.0+sig), lo=MathMin(o,pc)*(1.0-sig);
   MqlRates r[]; int n=CopyRates(_Symbol,PERIOD_M5,d0+g_nbOpen*60,TimeCurrent(),r); if(n<2) return;
   datetime cur=iTime(_Symbol,PERIOD_M5,0); double pv=0,v=0,c1=0;
   for(int i=0;i<n;i++)
     {
      if(r[i].time>=cur) continue;
      double w=(double)MathMax(1,r[i].tick_volume);
      pv+=(r[i].high+r[i].low+r[i].close)/3.0*w; v+=w; c1=r[i].close;
     }
   if(v<=0 || c1<=0) return;
   double vwap=pv/v; bool have=false;
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurs() || PositionGetInteger(POSITION_MAGIC)!=InpMagic) continue;
      bool isLong=(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY);
      if((isLong && c1<MathMax(up,vwap)) || (!isLong && c1>MathMin(lo,vwap))) trade.PositionClose(tk); else have=true;
     }
   if(have || nowMin>g_nbLast || !CanTrade()) return;
   double dist=InpNB_HardSL_ATR*atrD;
   if(InpNB_Long && c1>up && c1>vwap) OpenTrade(1,dist,"FQB_NOISE");
   else if(InpNB_Short && c1<lo && c1<vwap) OpenTrade(-1,dist,"FQB_NOISE");
  }

void ProcessMR(int nowMin,double atrD)
  {
   if(nowMin!=g_mrMin || atrD<=0) return;
   double b[]; if(CopyBuffer(g_hRsi,0,0,1,b)!=1) return;
   double rsi=b[0], c=SymbolInfoDouble(_Symbol,SYMBOL_BID);
   double h=iHigh(_Symbol,PERIOD_D1,0), l=iLow(_Symbol,PERIOD_D1,0), ph=iHigh(_Symbol,PERIOD_D1,1);
   double ibs=(h>l)?(c-l)/(h-l):0.5; bool have=false;
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurs() || PositionGetInteger(POSITION_MAGIC)!=InpMagic+1) continue;
      double held=(double)(TimeCurrent()-(datetime)PositionGetInteger(POSITION_TIME))/86400.0;
      if((InpMR_ExitPrevHigh && c>ph) || rsi>InpMR_ExitRSI || held>=InpMR_MaxHold-0.5) trade.PositionClose(tk); else have=true;
     }
   if(have || !CanTrade()) return;
   if(InpMR_TrendMA>0) { double m[]; if(CopyBuffer(g_hMa,0,0,1,m)!=1 || c<m[0]) return; }
   if(rsi<InpMR_RSI && ibs<InpMR_IBS) OpenTrade(1,InpMR_SL_ATR*atrD,"FQB_MR",InpMagic+1,InpMR_RiskPct);
  }

void ProcessORB(datetime d0,int nowMin,double atrD)
  {
   if(nowMin!=g_nbOpen+InpORB_Min || atrD<=0) return;
   MqlRates r[]; int n=CopyRates(_Symbol,PERIOD_M5,d0+g_nbOpen*60,d0+(g_nbOpen+InpORB_Min)*60-1,r);
   if(n<MathMax(1,InpORB_Min/5)) return;
   double o=r[0].open, c=r[n-1].close, h=r[0].high, l=r[0].low;
   for(int i=1;i<n;i++) { h=MathMax(h,r[i].high); l=MathMin(l,r[i].low); }
   if(c==o || !CanTrade()) return;
   int dir=(c>o)?1:-1;
   if((dir>0 && !InpORB_Long) || (dir<0 && !InpORB_Short)) return;
   double px=(dir>0)?SymbolInfoDouble(_Symbol,SYMBOL_ASK):SymbolInfoDouble(_Symbol,SYMBOL_BID);
   double dist=(InpORB_StopMode==1)?InpORB_StopATR*atrD:((dir>0)?px-l:h-px);
   if(dist<InpORB_MinStopATR*atrD) return;
   OpenTrade(dir,dist,"FQB_ORB",InpMagic+2,InpORB_RiskPct);
  }

double CalcLots(ENUM_ORDER_TYPE t,double price,double sl,double riskPct)
  {
   double risk=RiskMoney(riskPct); if(risk<=0) return 0;
   double perLot=0; if(!OrderCalcProfit(t,_Symbol,1.0,price,sl,perLot)) return 0;
   perLot=MathAbs(perLot); if(perLot<=0) return 0;
   double step=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN), vmax=SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   double lots=MathFloor(risk/perLot/step)*step, margin=0;
   if(OrderCalcMargin(t,_Symbol,1.0,price,margin) && margin>0)
      lots=MathMin(lots,MathFloor(0.8*AccountInfoDouble(ACCOUNT_MARGIN_FREE)/margin/step)*step);
   lots=NormalizeDouble(MathMin(lots,vmax),2);
   return (lots<vmin)?0:lots;
  }

double SessionVWAP15(datetime d0)
  {
   MqlRates r[]; int n=CopyRates(_Symbol,PERIOD_M15,d0+g_fvgSess*60,iTime(_Symbol,PERIOD_M15,1),r);
   double pv=0,v=0;
   for(int i=0;i<n;i++) { double w=(double)r[i].tick_volume; pv+=(r[i].high+r[i].low+r[i].close)/3.0*w; v+=w; }
   return (v>0)?pv/v:0;
  }

void ProcessFVG(double atrD)
  {
   datetime t15=iTime(_Symbol,PERIOD_M15,0); if(t15==g_lastM15) return; g_lastM15=t15;
   DeleteFvgOrders(false);
   MqlDateTime dt; TimeToStruct(t15,dt); int m=dt.hour*60+dt.min;   // = heure de cloture de la bougie 1
   if(m<g_fvgStart || m>g_fvgEnd || atrD<=0) return;
   datetime d0=t15-(t15%86400);
   if(d0!=g_fvgDay) { g_fvgDay=d0; g_fvgCount=0; }
   if(g_fvgCount>=InpFVG_MaxPerDay || iTime(_Symbol,PERIOD_M15,3)<d0) return;
   double h1=iHigh(_Symbol,PERIOD_M15,1), l1=iLow(_Symbol,PERIOD_M15,1), c1=iClose(_Symbol,PERIOD_M15,1);
   double h3=iHigh(_Symbol,PERIOD_M15,3), l3=iLow(_Symbol,PERIOD_M15,3);
   int dir=(l1>h3)?1:((h1<l3)?-1:0); if(dir==0) return;
   double vw=SessionVWAP15(d0); if(vw<=0) return;
   if((dir>0 && !(c1>vw)) || (dir<0 && !(c1<vw))) return;
   double ep=(dir>0)?l1:h1, far=(dir>0)?h3:l3, sl=(dir>0)?l3:h3;
   if(MathAbs(ep-far)<InpFVG_MinGapATR*atrD) return;
   double risk=(ep-sl)*dir; if(risk<=0) return;
   g_fvgCount++;
   if(!CanTrade()) return;
   int dg=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
   double tp=NormalizeDouble(ep+dir*InpFVG_TargetR*risk,dg); ep=NormalizeDouble(ep,dg); sl=NormalizeDouble(sl,dg);
   double lots=CalcLots((dir>0)?ORDER_TYPE_BUY:ORDER_TYPE_SELL,ep,sl,InpFVG_RiskPct); if(lots<=0) return;
   trade.SetExpertMagicNumber(InpMagic+3);
   double ask=SymbolInfoDouble(_Symbol,SYMBOL_ASK), bid=SymbolInfoDouble(_Symbol,SYMBOL_BID);
   bool ok;
   if(dir>0) ok=(ask<=ep)?trade.Buy(lots,_Symbol,0,sl,tp,"FQB_FVG"):trade.BuyLimit(lots,ep,_Symbol,sl,tp,ORDER_TIME_GTC,0,"FQB_FVG");
   else      ok=(bid>=ep)?trade.Sell(lots,_Symbol,0,sl,tp,"FQB_FVG"):trade.SellLimit(lots,ep,_Symbol,sl,tp,ORDER_TIME_GTC,0,"FQB_FVG");
   if(!ok) Print("FVG order failed: ",trade.ResultRetcodeDescription());
  }

void ProcessNight(int nowMin,double atrD)
  {
   datetime d0=TimeCurrent()-(TimeCurrent()%86400); bool have=false;
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurs() || PositionGetInteger(POSITION_MAGIC)!=InpMagic+4) continue;
      if((datetime)PositionGetInteger(POSITION_TIME)<d0 && nowMin>=g_nightOut) trade.PositionClose(tk); else have=true;
     }
   if(have || nowMin!=g_nightIn || atrD<=0 || !CanTrade()) return;
   OpenTrade(1,InpNight_StopATR*atrD,"FQB_NIGHT",InpMagic+4,InpNight_RiskPct);
  }

bool HasOurPositions()
  {
   for(int i=PositionsTotal()-1;i>=0;i--) { if(PositionGetTicket(i)!=0 && IsOurs()) return true; }
   return false;
  }

void OnTick()
  {
   long id=(long)((TimeCurrent()-InpResetHourServer*3600)/86400);
   if(id!=g_dayId) NewDay(id);
   Guard();
   datetime bar=iTime(_Symbol,InpTF,0); bool newBar=(bar!=g_lastBar); if(newBar) g_lastBar=bar;
   MqlDateTime dt; TimeToStruct(TimeCurrent(),dt); int nowMin=dt.hour*60+dt.min;
   int flat=(dt.day_of_week==5)?g_friFlatMin:g_flatMin;
   if(nowMin>=flat) { CloseIntraday(); return; }
   if(InpStrategy==STRAT_RANGE) ManagePositions(newBar);
   if(!newBar) return;
   datetime today=TimeCurrent()-(TimeCurrent()%86400);
   if(today!=g_sessDay)
     { g_sessDay=today; for(int k=0;k<2;k++) { g_s[k].built=false; g_s[k].dead=false; g_s[k].longDone=false; g_s[k].shortDone=false; } }
   RefreshNews();
   double a[]; if(CopyBuffer(g_hAtrD,0,1,1,a)!=1) return;
   double c1=iClose(_Symbol,InpTF,1); int score=TrendScore();
   bool port=(InpStrategy==STRAT_PORT);
   if(InpStrategy==STRAT_NOISE || InpStrategy==STRAT_COMBO || (port && InpPort_Noise)) ProcessNoise(today,nowMin,a[0]);
   if(InpStrategy==STRAT_MR || InpStrategy==STRAT_COMBO || (port && InpPort_MR)) ProcessMR(nowMin,a[0]);
   if(InpStrategy==STRAT_ORB || (port && InpPort_ORB)) ProcessORB(today,nowMin,a[0]);
   if(InpStrategy==STRAT_FVGN) { if(InpFVG_On) ProcessFVG(a[0]); if(InpNight_On) ProcessNight(nowMin,a[0]); }
   if(InpStrategy==STRAT_RANGE) for(int k=0;k<2;k++) ProcessSession(g_s[k],nowMin,a[0],score,c1);
   if(!g_tester)
     {
      double eq=AccountInfoDouble(ACCOUNT_EQUITY);
      Comment(StringFormat("FTMO Quant Breakout | init %.0f | day P/L %.2f%% (guard -%.2f%%, FTMO -%.1f%%) | total %.2f%% (guard -%.2f%%) | target %.1f%%\ntrades today %d/%d | losses in row %d | trend score %d | trading days %d | %s",
              g_init,(eq-g_dayStartBal)/g_init*100.0,InpSafety*g_dailyPct,g_dailyPct,(eq-g_init)/g_init*100.0,(TotalRef()-GuardTotFloor())/g_init*100.0,InpProfitTargetPct,
              g_tradesToday,InpMaxTradesPerDay,g_lossesRow,score,g_tradeDays,g_haltAll?"STOPPED":(g_haltDay?"halted today":(NewsBlocked()?"news block":"active"))));
     }
  }

void OnTradeTransaction(const MqlTradeTransaction &tr,const MqlTradeRequest &rq,const MqlTradeResult &rs)
  {
   if(tr.type!=TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(tr.deal)) return;
   long mg=HistoryDealGetInteger(tr.deal,DEAL_MAGIC); if(mg<InpMagic || mg>InpMagic+4) return;
   long entry=HistoryDealGetInteger(tr.deal,DEAL_ENTRY);
   int dg=(int)SymbolInfoInteger(_Symbol,SYMBOL_DIGITS);
   long posId=HistoryDealGetInteger(tr.deal,DEAL_POSITION_ID);
   string kR="FQB_TGR_"+IntegerToString(posId);
   if(entry==DEAL_ENTRY_IN)
     {
      g_tradesToday++;
      if(g_lastTradeDay!=g_dayId) { g_lastTradeDay=g_dayId; g_tradeDays++; }
      double px=HistoryDealGetDouble(tr.deal,DEAL_PRICE), vol=HistoryDealGetDouble(tr.deal,DEAL_VOLUME), sl=0, tp=0, loss=0;
      bool buy=(HistoryDealGetInteger(tr.deal,DEAL_TYPE)==DEAL_TYPE_BUY);
      string nm=StratName(HistoryDealGetString(tr.deal,DEAL_COMMENT));
      if(mg==InpMagic+3) nm="FVG"; else if(mg==InpMagic+4) nm="Nuit";
      if(PositionSelectByTicket(posId)) { sl=PositionGetDouble(POSITION_SL); tp=PositionGetDouble(POSITION_TP); }
      if(sl>0) OrderCalcProfit(buy?ORDER_TYPE_BUY:ORDER_TYPE_SELL,_Symbol,vol,px,sl,loss);
      loss=MathAbs(loss); if(loss>0) GlobalVariableSet(kR,loss);
      string goal=(nm=="Nuit")?"sortie prevue au prochain jour de bourse, 15h25 heure de Paris"
                              :((sl>0&&tp>0)?StringFormat("RR vise 1:%.1f",MathAbs(tp-px)/MathAbs(px-sl)):"sortie avant la cloture US");
      Tg(StringFormat("OUVERTURE %s - %s %s\n%.2f lots @ %s\nStop : %s | Objectif : %s\nRisque : %.0f $ (%.2f %% du capital initial)\n%s",
                      nm,buy?"ACHAT":"VENTE",_Symbol,vol,DoubleToString(px,dg),sl>0?DoubleToString(sl,dg):"-",
                      (tp>0&&nm!="Nuit")?DoubleToString(tp,dg):"-",loss,loss/g_init*100.0,goal));
     }
   else if(entry==DEAL_ENTRY_OUT || entry==DEAL_ENTRY_OUT_BY)
     {
      double p=HistoryDealGetDouble(tr.deal,DEAL_PROFIT)+HistoryDealGetDouble(tr.deal,DEAL_SWAP)+HistoryDealGetDouble(tr.deal,DEAL_COMMISSION);
      if(p<0) g_lossesRow++; else if(p>0) g_lossesRow=0;
      long rs=HistoryDealGetInteger(tr.deal,DEAL_REASON);
      string why=(rs==DEAL_REASON_SL)?"stop touche":((rs==DEAL_REASON_TP)?"objectif atteint":"fermeture par le bot");
      string nm=(mg==InpMagic+3)?"FVG":((mg==InpMagic+4)?"Nuit":StratName(HistoryDealGetString(tr.deal,DEAL_COMMENT)));
      double risk=GlobalVariableCheck(kR)?GlobalVariableGet(kR):0, bal=AccountInfoDouble(ACCOUNT_BALANCE);
      string rtxt=(risk>0)?StringFormat(" (%+.2f R)",p/risk):"";
      Tg(StringFormat("CLOTURE %s %s - %s\nResultat : %+.2f $%s\nSortie @ %s\nJour : %+.2f %% | Total challenge : %+.2f %% (objectif +%.0f %%)\nSolde : %.2f $",
                      nm,_Symbol,why,p,rtxt,DoubleToString(HistoryDealGetDouble(tr.deal,DEAL_PRICE),dg),
                      (bal-g_dayStartBal)/g_init*100.0,(bal-g_init)/g_init*100.0,InpProfitTargetPct,bal));
      if(!PositionSelectByTicket(posId) && GlobalVariableCheck(kR)) GlobalVariableDel(kR);
     }
   SaveState();
  }

double OnTester()
  {
   int done=g_pass+g_fail;
   double rate=(done>0)?100.0*g_pass/done:0;
   string line=StringFormat("%s %s %s->%s | mode=%d risk=%.2f%% target=%.1f%% trend=%d A=%d B=%d | net=%.0f trades=%d PF=%.2f winrate=%.1f%% maxEqDD=%.2f%% sharpe=%.2f | challenges: pass=%d fail=%d unfinished=%d passRate=%.0f%% avgDaysToPass=%.1f | worstDailyLoss=%.2f%% worstTotalLoss=%.2f%%",
      _Symbol,EnumToString(InpTF),TimeToString((datetime)SeriesInfoInteger(_Symbol,InpTF,SERIES_FIRSTDATE),TIME_DATE),TimeToString(TimeCurrent(),TIME_DATE),
      (int)InpMode,InpRiskPct,InpProfitTargetPct,(int)InpUseTrendFilter,(int)InpA_On,(int)InpB_On,
      TesterStatistics(STAT_PROFIT),(int)TesterStatistics(STAT_TRADES),TesterStatistics(STAT_PROFIT_FACTOR),
      TesterStatistics(STAT_TRADES)>0?100.0*TesterStatistics(STAT_PROFIT_TRADES)/TesterStatistics(STAT_TRADES):0.0,
      TesterStatistics(STAT_EQUITY_DDREL_PERCENT),TesterStatistics(STAT_SHARPE_RATIO),
      g_pass,g_fail,g_timeouts,rate,g_pass>0?g_passDaysSum/g_pass:0.0,g_worstDaily,g_worstTotal);
   Print(line);
   int f=FileOpen("FTMO_Quant_results.txt",FILE_READ|FILE_WRITE|FILE_TXT|FILE_ANSI|FILE_COMMON);
   if(f!=INVALID_HANDLE) { FileSeek(f,0,SEEK_END); FileWrite(f,line); FileClose(f); }
   return rate;
  }
//+------------------------------------------------------------------+
