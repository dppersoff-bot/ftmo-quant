//+------------------------------------------------------------------+
//|                                             FTMO_Quant_Desk.mq5  |
//|  Bot multi-marches / multi-strategies pilote par FTMO_Quant      |
//|  - strategies journalieres (Connors, IBS, fin de mois) + nuit    |
//|  - garde-fous FTMO 2-Step (perte jour / perte totale / objectif) |
//|  - jours de trading minimum, notifications push + Telegram       |
//|  MQL5 pur, sans DLL : compatible VPS MetaQuotes.                 |
//+------------------------------------------------------------------+
#property copyright "elgrandedodo - FTMO_Quant"
#property version   "2.00"
#property description "Un seul graphique suffit : le bot trade tous les marches listes dans InpSlots."
#include <Trade\Trade.mqh>

input group "=== Compte FTMO ==="
input double InpInitialBalance   = 0;      // Capital initial du challenge (0 = detecte au premier lancement)
input double InpTargetPct        = 10.0;   // Objectif % (10 = Challenge, 5 = Verification, 0 = compte finance)
input double InpDailyLossPct     = 5.0;    // Perte max du jour FTMO %
input double InpMaxLossPct       = 10.0;   // Perte max totale FTMO %
input double InpSafety           = 0.80;   // Le bot s'arrete a 80 % des limites FTMO
input int    InpResetHourServer  = 1;      // Remise a zero du jour FTMO (minuit Paris = 01:00 serveur)
input int    InpMinTradingDays   = 4;      // Jours de trading minimum FTMO
input bool   InpMinDaysHelper    = true;   // Objectif atteint avant 4 jours : micro-trade de 1 minute par jour manquant

input group "=== Risque ==="
input double InpRiskScale        = 1.0;    // Multiplie le risque de toutes les strategies (1 = tel que dans InpSlots)
input int    InpMaxOpen          = 4;      // Positions ouvertes en meme temps, au plus
input double InpDailySoftStopPct = 2.5;    // Plus de nouvelle position si le jour est a -x %
input int    InpDayLossSlots     = 2;      // Risque d'un trade <= marge restante du jour / N
input int    InpTotalLossSlots   = 4;      // Risque d'un trade <= marge restante totale / N

input group "=== Strategies (ecrit par desk.py) ==="
// Format : famille:symbole:sens:param=val,param=val:risque% ; separees par ';'
// familles : rsi2 double7 r3 cumrsi pctb hilo3 downdays ibs tom night
input string InpSlots            = "ibs:US100.cash:L:th=0.2,ma=0:0.75;rsi2:US500.cash:L:th=10,ma=200,exit=ma5:0.75";
input string InpDecisionTime     = "22:50"; // Heure de decision journaliere (serveur), ~10 min avant la cloture
input string InpNightEntry       = "22:45"; // [night] achat (serveur)
input string InpNightExit        = "16:25"; // [night] revente le jour de bourse suivant (serveur)
input double InpStopATR          = 3.0;     // Stop catastrophe des strategies journalieres, x ATR(14) D1
input double InpNightStopATR     = 1.0;     // Stop de la strategie de nuit, x ATR(14) D1
input int    InpMaxHoldDays      = 10;      // Sortie forcee apres x jours de bourse
input double InpMaxSpreadATR     = 0.05;    // Pas d'entree si spread > x ATR(D1)

input group "=== Notifications ==="
input bool   InpPush             = true;   // Push sur l'appli MetaTrader du telephone (MetaQuotes ID dans Outils > Options > Notifications)
input bool   InpTG_On            = false;  // Telegram (en plus) : ajouter https://api.telegram.org dans Outils > Options > Expert Advisors
input string InpTG_Token         = "";
input string InpTG_Chat          = "";
input int    InpDailyReportHour  = 23;     // Bilan du jour envoye a cette heure serveur (-1 = jamais)
input long   InpMagic            = 26113000;

#define MAXS 40
#define HELPER_MAGIC (InpMagic)
struct SSlot
  {
   string fam, sym; int side; double risk; double p1, p2, p3; int exitMode; bool ok; long magic; string key;
  };
SSlot  g_s[MAXS]; int g_n=0;
CTrade trade;
bool   g_tester=false;
double g_init=0, g_dayStart=0; long g_dayId=-1, g_lastTradeDay=-1; int g_tradeDays=0;
bool   g_haltDay=false, g_haltAll=false, g_targetHit=false;
int    g_dec=0, g_nIn=0, g_nOut=0; long g_lastDecDay=-1, g_lastNightIn=-1, g_lastReport=-1, g_lastHelper=-1;

//---------------------------------------------------------------- outils
string GV(string k) { return "FQD_"+IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN))+"_"+k; }
int    HM(string s) { string p[]; if(StringSplit(s,':',p)!=2) return -1; return (int)StringToInteger(p[0])*60+(int)StringToInteger(p[1]); }
int    NowMin() { MqlDateTime d; TimeToStruct(TimeCurrent(),d); return d.hour*60+d.min; }
long   DayId() { return (long)((TimeCurrent()-InpResetHourServer*3600)/86400); }
long   CalDay() { return (long)(TimeCurrent()/86400); }
double Pct(double v) { return g_init>0?v/g_init*100.0:0; }

string UrlEnc(string s)
  {
   uchar b[]; int n=StringToCharArray(s,b,0,WHOLE_ARRAY,CP_UTF8); string o="";
   for(int i=0;i<n-1;i++)
     { uchar c=b[i];
       if((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_'||c=='.'||c=='~') o+=CharToString(c);
       else o+=StringFormat("%%%02X",c); }
   return o;
  }

//---------------------------------------------------------------- messages : push court (telephone) + Telegram detaille
string g_closeWhy="";                       // raison des fermetures de securite (garde FTMO)
string Esc(string s) { StringReplace(s,"&","&amp;"); StringReplace(s,"<","&lt;"); StringReplace(s,">","&gt;"); return s; }

void SendTg(string html)
  {
   if(g_tester || !InpTG_On || InpTG_Token=="" || InpTG_Chat=="") return;
   string body="chat_id="+UrlEnc(InpTG_Chat)+"&parse_mode=HTML&disable_web_page_preview=true&text="+UrlEnc(html);
   char post[],res[]; string rh; StringToCharArray(body,post,0,StringLen(body));
   ResetLastError();
   int code=WebRequest("POST","https://api.telegram.org/bot"+InpTG_Token+"/sendMessage",
                       "Content-Type: application/x-www-form-urlencoded\r\n",8000,post,res,rh);
   if(code!=200) PrintFormat("Telegram : echec code %d erreur %d %s",code,GetLastError(),CharArrayToString(res));
  }

void Notify(string push,string html="")
  {
   Print("[FTMO Desk ",AccountInfoInteger(ACCOUNT_LOGIN),"] ",push);
   if(g_tester) return;
   if(InpPush && TerminalInfoInteger(TERMINAL_NOTIFICATIONS_ENABLED)) SendNotification(StringSubstr("FTMO Desk : "+push,0,255));
   SendTg(html=="" ? Esc(push) : html);
  }

int LastSunday(int y,int mon) { return mon==3 ? 31-((5*y/4+4)%7) : 31-((5*y/4+1)%7); }
datetime ParisNow()
  {
   datetime g=TimeGMT(); MqlDateTime d; TimeToStruct(g,d); bool dst=false;
   if(d.mon>3 && d.mon<10) dst=true;
   else if(d.mon==3)  { int ls=LastSunday(d.year,3);  dst=(d.day>ls || (d.day==ls && d.hour>=1)); }
   else if(d.mon==10) { int ls=LastSunday(d.year,10); dst=(d.day<ls || (d.day==ls && d.hour<1)); }
   return g+(dst?7200:3600);
  }
string ParisHM(int serverMin)
  {
   long off=(long)MathRound((double)(TimeTradeServer()-ParisNow())/3600.0)*60;
   int m=(int)((serverMin-off)%1440); if(m<0) m+=1440;
   return StringFormat("%dh%02d",m/60,m%60);
  }
string Stamp() { return TimeToString(ParisNow(),TIME_DATE|TIME_MINUTES)+" (Paris)"; }
string Mkt(string s)
  {
   if(s=="FRA40.cash") return "CAC 40";      if(s=="US100.cash") return "Nasdaq 100"; if(s=="US30.cash") return "Dow Jones";
   if(s=="US500.cash") return "SP 500";      if(s=="USOIL.cash") return "Petrole WTI"; if(s=="UKOIL.cash") return "Petrole Brent";
   if(s=="GER40.cash") return "DAX 40";      if(s=="US2000.cash") return "Russell 2000"; if(s=="UK100.cash") return "FTSE 100";
   if(s=="EU50.cash") return "Euro Stoxx 50"; if(s=="JP225.cash") return "Nikkei 225"; if(s=="XAUUSD") return "Or";
   return s;
  }
string Px(string sym,double v) { return DoubleToString(v,(int)SymbolInfoInteger(sym,SYMBOL_DIGITS)); }
string Bar(double f) { f=MathMax(0.0,MathMin(1.0,f)); int n=(int)MathRound(f*10); string s=""; for(int i=0;i<10;i++) s+=(i<n)?"▰":"▱"; return s; }

string AccountBlock()
  {
   double eq=AccountInfoDouble(ACCOUNT_EQUITY), tgt=g_init*(1.0+InpTargetPct/100.0);
   double frac=(InpTargetPct>0)?(eq-g_init)/(tgt-g_init):0;
   return StringFormat("\n<b>Compte</b> : %.2f $ (capital de depart %.0f $)\n"
                       "Jour : <b>%+.2f %%</b> · pause auto a -%.1f %% (marge %.0f $)\n"
                       "Challenge : <b>%+.2f %%</b> / +%.0f %% · reste %.0f $\n%s %.0f %%\n"
                       "Arret de securite a -%.1f %% (marge %.0f $)\n"
                       "Positions %d/%d · jours de trading %d/%d",
                       eq,g_init,Pct(eq-g_dayStart),InpSafety*InpDailyLossPct,eq-GuardDayFloor(),
                       Pct(eq-g_init),InpTargetPct,MathMax(0.0,tgt-eq),Bar(frac),MathMax(0.0,frac*100),
                       InpSafety*InpMaxLossPct,eq-GuardTotFloor(),CountOurs(),InpMaxOpen,g_tradeDays,InpMinTradingDays);
  }

double IbsNow(string sym)
  {
   MqlRates r[]; ArraySetAsSeries(r,true); if(CopyRates(sym,PERIOD_D1,0,1,r)<1) return -1;
   double rg=r[0].high-r[0].low; return rg>0?(SymbolInfoDouble(sym,SYMBOL_BID)-r[0].low)/rg:-1;
  }
string IndicatorNow(SSlot &s)
  {
   if(s.fam=="ibs") return StringFormat("IBS %.2f",IbsNow(s.sym));
   if(s.fam=="rsi2" || s.fam=="r3" || s.fam=="cumrsi")
     { double c[],r[]; if(Closes(s.sym,40,c)>=40 && RsiSeries(c,2,1,r)) return StringFormat("RSI(2) %.1f",r[0]); }
   return s.fam;
  }
string EntryRule(SSlot &s)
  {
   if(s.fam=="ibs")  return StringFormat("IBS < %.2f : le marche cloture dans le bas de sa journee, rebond attendu (retour a la moyenne)",s.p1);
   if(s.fam=="rsi2") return StringFormat("RSI(2) < %.0f%s : repli court dans la tendance",s.p1,s.p2>0?" au-dessus de la moyenne 200 j":"");
   return s.fam+" (regle Connors)";
  }
string ExitRule(SSlot &s)
  {
   if(s.fam=="ibs")  return StringFormat("IBS > %.2f ou cloture au-dessus du plus haut de la veille",1-s.p1);
   if(s.fam=="rsi2") return s.exitMode==1?"RSI(2) > 70":"cloture au-dessus de la moyenne 5 jours";
   return "regle de sortie de "+s.fam;
  }
string PositionsBlock()
  {
   string out=""; int k=0;
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0) continue; long m=PositionGetInteger(POSITION_MAGIC);
      if(!IsOurMagic(m) || m==HELPER_MAGIC) continue;
      string sym=PositionGetString(POSITION_SYMBOL); k++;
      double pnl=PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP);
      int days=MathMax(0,iBarShift(sym,PERIOD_D1,(datetime)PositionGetInteger(POSITION_TIME),false));
      out+=StringFormat("\n• <b>%s</b> : %.2f lot @ %s · actuel %s · <b>%+.2f $</b> · stop %s · %d j",
                        Esc(Mkt(sym)),PositionGetDouble(POSITION_VOLUME),Px(sym,PositionGetDouble(POSITION_PRICE_OPEN)),
                        Px(sym,PositionGetDouble(POSITION_PRICE_CURRENT)),pnl,Px(sym,PositionGetDouble(POSITION_SL)),days);
     }
   return k==0 ? "\nAucune position ouverte." : out;
  }

void SaveState()
  {
   if(g_tester) return;
   GlobalVariableSet(GV("init"),g_init); GlobalVariableSet(GV("dayStart"),g_dayStart); GlobalVariableSet(GV("dayId"),(double)g_dayId);
   GlobalVariableSet(GV("haltDay"),g_haltDay); GlobalVariableSet(GV("haltAll"),g_haltAll); GlobalVariableSet(GV("target"),g_targetHit);
   GlobalVariableSet(GV("tdays"),g_tradeDays); GlobalVariableSet(GV("lastTD"),(double)g_lastTradeDay);
  }

//---------------------------------------------------------------- lecture des slots
bool IsOurMagic(long m) { return m>=InpMagic && m<InpMagic+1000; }
uint StrHash(string s) { uint h=2166136261; for(int i=0;i<StringLen(s);i++) { h^=(uint)StringGetCharacter(s,i); h*=16777619; } return h; }
double ParamOf(string params,string key,double def)
  {
   string kv[]; int n=StringSplit(params,',',kv);
   for(int i=0;i<n;i++) { string p[]; if(StringSplit(kv[i],'=',p)==2 && p[0]==key) return StringToDouble(p[1]); }
   return def;
  }
string ParamStr(string params,string key,string def)
  {
   string kv[]; int n=StringSplit(params,',',kv);
   for(int i=0;i<n;i++) { string p[]; if(StringSplit(kv[i],'=',p)==2 && p[0]==key) return p[1]; }
   return def;
  }

bool ParseSlots()
  {
   string items[]; int n=StringSplit(InpSlots,';',items); g_n=0;
   for(int i=0;i<n && g_n<MAXS;i++)
     {
      string it=items[i]; StringTrimLeft(it); StringTrimRight(it); if(it=="") continue;
      string f[]; if(StringSplit(it,':',f)!=5) { Print("Slot ignore (format) : ",it); continue; }
      SSlot s; s.fam=f[0]; s.sym=f[1]; s.side=(f[2]=="S")?-1:1; s.risk=StringToDouble(f[4]); s.ok=true;
      string pr=f[3];
      if(!SymbolSelect(s.sym,true)) { Print("Symbole introuvable : ",s.sym); continue; }
      s.p1=0; s.p2=0; s.p3=0; s.exitMode=0;
      if(s.fam=="rsi2")          { s.p1=ParamOf(pr,"th",10); s.p2=ParamOf(pr,"ma",200); s.exitMode=(ParamStr(pr,"exit","ma5")=="rsi70")?1:0; }
      else if(s.fam=="double7")  { s.p1=ParamOf(pr,"n",7);   s.p2=ParamOf(pr,"ma",200); }
      else if(s.fam=="r3")       { s.p1=ParamOf(pr,"th",10);  s.p2=ParamOf(pr,"ma",200); }
      else if(s.fam=="cumrsi")   { s.p1=ParamOf(pr,"th",35);  s.p2=ParamOf(pr,"ma",200); s.p3=ParamOf(pr,"days",2); }
      else if(s.fam=="pctb")     { s.p1=ParamOf(pr,"th",0.2); s.p2=ParamOf(pr,"ma",200); s.p3=ParamOf(pr,"days",3); }
      else if(s.fam=="hilo3")    { s.p1=ParamOf(pr,"days",3); s.p2=ParamOf(pr,"ma",200); }
      else if(s.fam=="downdays") { s.p1=ParamOf(pr,"days",4); s.p2=ParamOf(pr,"ma",200); }
      else if(s.fam=="ibs")      { s.p1=ParamOf(pr,"th",0.2); s.p2=ParamOf(pr,"ma",0); }
      else if(s.fam=="tom")      { s.p1=ParamOf(pr,"enter_before",1); s.p2=ParamOf(pr,"exit_day",3); }
      else if(s.fam=="night")    { s.p1=ParamOf(pr,"stop_atr",InpNightStopATR); }
      else { Print("Famille inconnue : ",s.fam); continue; }
      s.key=s.fam+"|"+s.sym+"|"+f[2]; s.magic=InpMagic+1+(long)(StrHash(s.key)%998);   // stable si l'ordre des slots change
      g_s[g_n++]=s;
     }
   return g_n>0;
  }

//---------------------------------------------------------------- indicateurs D1 (barre 0 = aujourd'hui, prix actuel = cloture)
int Closes(string sym,int count,double &c[]) { ArraySetAsSeries(c,true); return CopyClose(sym,PERIOD_D1,0,count,c); }

// RSI de Wilder (meme recurrence que pandas ewm(alpha=1/n, adjust=False)) ; r[i] = RSI au jour i (series)
bool RsiSeries(const double &c[],int n,int len,double &r[])
  {
   int tot=ArraySize(c); if(tot<len+2) return false;
   ArrayResize(r,len); double au=0,ad=0; bool init=false;
   for(int i=tot-2;i>=0;i--)
     {
      double d=c[i]-c[i+1], up=MathMax(d,0), dn=MathMax(-d,0);
      if(!init) { au=up; ad=dn; init=true; } else { au=au+(up-au)/n; ad=ad+(dn-ad)/n; }
      if(i<len) r[i]=(ad==0)?100.0:100.0-100.0/(1.0+au/ad);
     }
   return true;
  }
double Sma(const double &c[],int start,int n) { double s=0; for(int i=start;i<start+n;i++) s+=c[i]; return s/n; }
double AtrD1(string sym,int shift=0)
  {
   MqlRates r[]; ArraySetAsSeries(r,true); if(CopyRates(sym,PERIOD_D1,shift,16,r)<16) return 0;
   double s=0; for(int i=0;i<14;i++) s+=MathMax(r[i].high-r[i].low,MathMax(MathAbs(r[i].high-r[i+1].close),MathAbs(r[i].low-r[i+1].close)));
   return s/14.0;
  }
bool TrendOk(const double &c[],double ma,int side)
  {
   if(ma<=0) return true; int m=(int)ma; if(ArraySize(c)<m) return false;
   double v=Sma(c,0,m); return side>0 ? c[0]>v : c[0]<v;
  }
int TradingDaysInMonthSoFar(string sym)
  {
   datetime t[]; ArraySetAsSeries(t,true); int n=CopyTime(sym,PERIOD_D1,0,30,t); if(n<=0) return 0;
   MqlDateTime d0; TimeToStruct(t[0],d0); int k=0;
   for(int i=0;i<n;i++) { MqlDateTime d; TimeToStruct(t[i],d); if(d.mon!=d0.mon) break; k++; }
   return k;
  }
int WeekdaysLeftInMonth()   // jours de semaine restants APRES aujourd'hui dans le mois (jours feries ignores)
  {
   MqlDateTime d; TimeToStruct(TimeCurrent(),d); int mon=d.mon, k=0; datetime t=TimeCurrent();
   for(int i=1;i<=10;i++) { MqlDateTime x; TimeToStruct(t+i*86400,x); if(x.mon!=mon) break; if(x.day_of_week>=1 && x.day_of_week<=5) k++; }
   return k;
  }

// Signal d'entree / sortie au moment de la decision (memes regles que signals/connors.py)
bool Signal(SSlot &s,bool wantExit)
  {
   double c[]; int need=(int)MathMax(s.p2,10)+15; if(Closes(s.sym,need,c)<need) return false;
   int sd=s.side;
   if(s.fam=="rsi2")
     {
      double r[]; if(!RsiSeries(c,2,3,r)) return false;
      if(wantExit) { if(s.exitMode==1) return sd>0?r[0]>70:r[0]<30; double m5=Sma(c,0,5); return sd>0?c[0]>m5:c[0]<m5; }
      return (sd>0?r[0]<s.p1:r[0]>100-s.p1) && TrendOk(c,s.p2,sd);
     }
   if(s.fam=="double7")
     {
      int n=(int)s.p1; double lo=c[ArrayMinimum(c,0,n)], hi=c[ArrayMaximum(c,0,n)];
      if(wantExit) return sd>0?c[0]>=hi:c[0]<=lo;
      return (sd>0?c[0]<=lo:c[0]>=hi) && TrendOk(c,s.p2,sd);
     }
   if(s.fam=="r3")
     {
      double r[]; if(!RsiSeries(c,2,5,r)) return false;
      if(wantExit) return sd>0?r[0]>70:r[0]<30;
      bool e=(sd>0)?(r[0]<r[1]&&r[1]<r[2]&&r[2]<r[3]&&r[3]<60&&r[0]<s.p1):(r[0]>r[1]&&r[1]>r[2]&&r[2]>r[3]&&r[3]>40&&r[0]>100-s.p1);
      return e && TrendOk(c,s.p2,sd);
     }
   if(s.fam=="cumrsi")
     {
      double r[]; int d=(int)s.p3; if(!RsiSeries(c,2,d+1,r)) return false;
      if(wantExit) return sd>0?r[0]>65:r[0]<35;
      double cr=0; for(int i=0;i<d;i++) cr+=r[i];
      return (sd>0?cr<s.p1:cr>100*d-s.p1) && TrendOk(c,s.p2,sd);
     }
   if(s.fam=="pctb")
     {
      int d=(int)s.p3; double b[]; ArrayResize(b,d+1);
      for(int k=0;k<=d;k++)
        { double m=Sma(c,k,5), v=0; for(int i=k;i<k+5;i++) v+=(c[i]-m)*(c[i]-m); double sdv=MathSqrt(v/4.0);
          b[k]=(sdv>0)?(c[k]-(m-sdv))/(2*sdv):0.5; }
      if(wantExit) return sd>0?b[0]>0.8:b[0]<0.2;
      for(int k=0;k<d;k++) if(sd>0?!(b[k]<s.p1):!(b[k]>1-s.p1)) return false;
      return TrendOk(c,s.p2,sd);
     }
   if(s.fam=="hilo3" || s.fam=="downdays")
     {
      if(wantExit) { double m5=Sma(c,0,5); return sd>0?c[0]>m5:c[0]<m5; }
      int d=(int)s.p1; MqlRates r[]; ArraySetAsSeries(r,true); if(CopyRates(s.sym,PERIOD_D1,0,d+2,r)<d+2) return false;
      for(int k=0;k<d;k++)
        {
         bool st;
         if(s.fam=="hilo3") st=(sd>0)?(r[k].high<r[k+1].high && r[k].low<r[k+1].low):(r[k].high>r[k+1].high && r[k].low>r[k+1].low);
         else               st=(sd>0)?(c[k]<c[k+1]):(c[k]>c[k+1]);
         if(!st) return false;
        }
      return TrendOk(c,s.p2,sd);
     }
   if(s.fam=="ibs")
     {
      MqlRates r[]; ArraySetAsSeries(r,true); if(CopyRates(s.sym,PERIOD_D1,0,2,r)<2) return false;
      double rg=r[0].high-r[0].low; if(rg<=0) return false; double v=(c[0]-r[0].low)/rg;
      if(wantExit) return sd>0?(v>1-s.p1 || c[0]>r[1].high):(v<s.p1 || c[0]<r[1].low);
      return (sd>0?v<s.p1:v>1-s.p1) && TrendOk(c,s.p2,sd);
     }
   if(s.fam=="tom")
     {
      if(wantExit) return TradingDaysInMonthSoFar(s.sym)==(int)s.p2;
      return WeekdaysLeftInMonth()==(int)s.p1-1;
     }
   return false;
  }

//---------------------------------------------------------------- risque et ordres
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
double GuardDayFloor() { return g_dayStart-InpSafety*InpDailyLossPct/100.0*g_init; }
double GuardTotFloor() { return g_init-InpSafety*InpMaxLossPct/100.0*g_init; }

int CountOurs()
  {
   int k=0; for(int i=PositionsTotal()-1;i>=0;i--) { if(PositionGetTicket(i)==0) continue; long m=PositionGetInteger(POSITION_MAGIC); if(IsOurMagic(m)) k++; }
   return k;
  }
ulong FindPos(SSlot &s)
  {
   for(int i=PositionsTotal()-1;i>=0;i--)
     { ulong tk=PositionGetTicket(i); if(tk==0) continue;
       if(PositionGetInteger(POSITION_MAGIC)==s.magic && PositionGetString(POSITION_SYMBOL)==s.sym) return tk; }
   return 0;
  }

bool CanOpen()
  {
   if(g_haltAll || g_haltDay || g_targetHit) return false;
   if(!g_tester && (!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))) return false;
   if(AccountInfoDouble(ACCOUNT_EQUITY)-g_dayStart <= -InpDailySoftStopPct/100.0*g_init) return false;
   return CountOurs()<InpMaxOpen;
  }

bool Open(SSlot &s,double slDist,string why)
  {
   double ask=SymbolInfoDouble(s.sym,SYMBOL_ASK), bid=SymbolInfoDouble(s.sym,SYMBOL_BID);
   int dg=(int)SymbolInfoInteger(s.sym,SYMBOL_DIGITS); double atr=AtrD1(s.sym);
   if(ask<=0 || bid<=0 || slDist<=0) return false;
   if(atr>0 && ask-bid>InpMaxSpreadATR*atr) { PrintFormat("%s : spread trop large, pas d'entree",s.sym); return false; }
   double eq=AccountInfoDouble(ACCOUNT_EQUITY), open=OpenRisk();
   double risk=g_init*s.risk*InpRiskScale/100.0;
   risk=MathMin(risk,(eq-GuardDayFloor()-open)/MathMax(1,InpDayLossSlots));
   risk=MathMin(risk,(eq-GuardTotFloor()-open)/MathMax(1,InpTotalLossSlots));
   if(risk<=0) return false;
   double px=(s.side>0)?ask:bid, sl=NormalizeDouble(px-s.side*slDist,dg);
   ENUM_ORDER_TYPE t=(s.side>0)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
   double perLot=0; if(!OrderCalcProfit(t,s.sym,1.0,px,sl,perLot) || perLot==0) return false; perLot=MathAbs(perLot);
   double step=SymbolInfoDouble(s.sym,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(s.sym,SYMBOL_VOLUME_MIN), vmax=SymbolInfoDouble(s.sym,SYMBOL_VOLUME_MAX);
   double lots=MathFloor(risk/perLot/step)*step, mg=0;
   if(OrderCalcMargin(t,s.sym,1.0,px,mg) && mg>0) lots=MathMin(lots,MathFloor(0.6*AccountInfoDouble(ACCOUNT_MARGIN_FREE)/mg/step)*step);
   lots=MathMin(lots,vmax); if(lots<vmin) { PrintFormat("%s : lot trop petit pour le risque (%.2f $)",s.sym,risk); return false; }
   trade.SetExpertMagicNumber(s.magic); trade.SetTypeFillingBySymbol(s.sym); trade.SetDeviationInPoints(50);
   string cm="FQD_"+s.fam;
   bool ok=(s.side>0)?trade.Buy(lots,s.sym,0,sl,0,cm):trade.Sell(lots,s.sym,0,sl,0,cm);
   if(!ok) { Print("Ordre refuse ",s.sym," : ",trade.ResultRetcodeDescription()); return false; }
   double fill=trade.ResultPrice()>0?trade.ResultPrice():px, loss=lots*perLot;
   if(HistoryDealSelect(trade.ResultDeal()))
     { long pid=HistoryDealGetInteger(trade.ResultDeal(),DEAL_POSITION_ID); GlobalVariableSet(GV("risk_"+IntegerToString(pid)),loss); }
   string sideTxt=(s.side>0)?"ACHAT":"VENTE";
   string push=StringFormat("%s %s : %.2f lot @ %s, stop %s, risque %.0f $ (%.2f %%)",sideTxt,Mkt(s.sym),lots,Px(s.sym,fill),Px(s.sym,sl),loss,Pct(loss));
   string html=StringFormat("<b>🟢 OUVERTURE · %s %s</b>\n%s · %s\n\n"
                            "<b>Pourquoi</b> : %s\n<b>Mesure</b> : %s\n\n"
                            "<b>Ordre</b> : %s %.2f lot au marche @ <b>%s</b>\n"
                            "<b>Stop loss</b> : <b>%s</b> (%.2f %% de l'entree, %.1f x ATR journalier)\n"
                            "<b>Take profit</b> : aucun, sortie par la regle (c'est ce qui a ete teste)\n"
                            "<b>Risque si stop</b> : <b>%.0f $</b> = %.2f %% du capital\n"
                            "<b>Sortie</b> : %s, verifiee chaque soir a %s (Paris) ; au plus tard apres %d jours de bourse\n%s",
                            sideTxt,Esc(Mkt(s.sym)),s.sym,Stamp(),Esc(EntryRule(s)),Esc(IndicatorNow(s)),
                            sideTxt,lots,Px(s.sym,fill),Px(s.sym,sl),MathAbs(fill-sl)/fill*100.0,atr>0?MathAbs(fill-sl)/atr:0,
                            loss,Pct(loss),Esc(ExitRule(s)),ParisHM(g_dec),InpMaxHoldDays,AccountBlock());
   Notify(push,html);
   return true;
  }

void CloseAllOurs(string why)
  {
   for(int i=PositionsTotal()-1;i>=0;i--)
     { ulong tk=PositionGetTicket(i); if(tk==0) continue; long m=PositionGetInteger(POSITION_MAGIC);
       if(IsOurMagic(m)) trade.PositionClose(tk); }
   Print("Fermeture de tout : ",why);
  }

//---------------------------------------------------------------- garde-fous FTMO
void NewDay()
  {
   g_dayId=DayId(); g_dayStart=AccountInfoDouble(ACCOUNT_BALANCE); g_haltDay=false; SaveState();
  }

void Guard()
  {
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   if(g_haltAll) return;
   if(eq<=GuardTotFloor())
     { g_closeWhy="arret de securite (perte totale)"; CloseAllOurs("garde perte totale"); g_closeWhy=""; g_haltAll=true; SaveState();
       Notify(StringFormat("ARRET DE SECURITE : compte a %.2f $ (%.2f %%). Tout est ferme, le bot ne trade plus.",eq,Pct(eq-g_init)),
              StringFormat("<b>⛔ ARRET DE SECURITE</b> · %s\nLe compte a touche -%.1f %% depuis le depart (garde du bot, avant la limite FTMO de -%.0f %%).\nToutes les positions sont fermees et <b>le bot ne trade plus</b> jusqu'a ce que tu le relances.\n%s",
                           Stamp(),InpSafety*InpMaxLossPct,InpMaxLossPct,AccountBlock())); return; }
   if(!g_haltDay && eq<=GuardDayFloor())
     { g_closeWhy="pause du jour (perte du jour)"; CloseAllOurs("garde perte du jour"); g_closeWhy=""; g_haltDay=true; SaveState();
       Notify(StringFormat("PAUSE DU JOUR : perte du jour %.2f %%. Tout est ferme, reprise demain.",Pct(eq-g_dayStart)),
              StringFormat("<b>⚠️ PAUSE DU JOUR</b> · %s\nPerte du jour <b>%.2f %%</b> : le bot ferme tout a -%.1f %% pour rester loin de la limite FTMO de -%.0f %%.\nIl reprend demain apres la remise a zero FTMO (minuit, Paris).\n%s",
                           Stamp(),Pct(eq-g_dayStart),InpSafety*InpDailyLossPct,InpDailyLossPct,AccountBlock())); return; }
   if(InpTargetPct>0 && !g_targetHit && eq>=g_init*(1.0+InpTargetPct/100.0))
     { g_closeWhy="objectif atteint"; CloseAllOurs("objectif"); g_closeWhy=""; g_targetHit=true; SaveState();
       string nxt=g_tradeDays>=InpMinTradingDays?"Jours minimum faits : le challenge est valide des que FTMO confirme (verifie ton espace FTMO)."
                                                :StringFormat("Il manque %d jour(s) de trading : le bot fera un micro-trade d'une minute par jour jusque-la.",InpMinTradingDays-g_tradeDays);
       Notify(StringFormat("OBJECTIF ATTEINT : %.2f $ (+%.2f %%), jours de trading %d/%d.",eq,Pct(eq-g_init),g_tradeDays,InpMinTradingDays),
              StringFormat("<b>🏁 OBJECTIF ATTEINT</b> · %s\nCompte a <b>%.2f $ (+%.2f %%)</b>. Toutes les positions sont fermees, plus de nouveau trade.\n%s\n%s",
                           Stamp(),eq,Pct(eq-g_init),nxt,AccountBlock())); }
  }

void MinDaysHelper()
  {
   if(!g_targetHit || !InpMinDaysHelper || g_tradeDays>=InpMinTradingDays || g_lastTradeDay==g_dayId || g_lastHelper==g_dayId || g_n==0) return;
   string sym=g_s[0].sym; double vmin=SymbolInfoDouble(sym,SYMBOL_VOLUME_MIN);
   trade.SetExpertMagicNumber(HELPER_MAGIC); trade.SetTypeFillingBySymbol(sym);
   if(trade.Buy(vmin,sym,0,0,0,"FQD_minday")) { g_lastHelper=g_dayId; Notify(StringFormat("Micro-trade jour minimum %d/%d sur %s.",g_tradeDays+1,InpMinTradingDays,sym)); }
  }
void CloseHelper()
  {
   for(int i=PositionsTotal()-1;i>=0;i--)
     { ulong tk=PositionGetTicket(i); if(tk==0 || PositionGetInteger(POSITION_MAGIC)!=HELPER_MAGIC) continue;
       if(TimeCurrent()-(datetime)PositionGetInteger(POSITION_TIME)>=60) trade.PositionClose(tk); }
  }

//---------------------------------------------------------------- logique des slots
int HeldDays(ulong tk,string sym)
  {
   datetime ot=(datetime)PositionGetInteger(POSITION_TIME);
   int b=iBarShift(sym,PERIOD_D1,ot,false); return MathMax(0,b);
  }

string BlockReason()
  {
   if(g_targetHit) return "objectif deja atteint";
   if(g_haltDay) return "pause du jour";
   if(CountOurs()>=InpMaxOpen) return StringFormat("deja %d positions ouvertes (maximum)",InpMaxOpen);
   if(AccountInfoDouble(ACCOUNT_EQUITY)-g_dayStart<=-InpDailySoftStopPct/100.0*g_init) return StringFormat("journee deja a -%.1f %%",InpDailySoftStopPct);
   return "trading non autorise";
  }

void DailyDecision()
  {
   string scan=""; int opened=0, closed=0;
   for(int i=0;i<g_n;i++)
     {
      if(g_s[i].fam=="night") continue;
      string nm=Esc(Mkt(g_s[i].sym)), ind=Esc(IndicatorNow(g_s[i]));
      ulong tk=FindPos(g_s[i]);
      if(tk!=0)
        {
         int held=HeldDays(tk,g_s[i].sym); bool ex=Signal(g_s[i],true), old=held>=InpMaxHoldDays;
         if(ex || old)
           {
            GlobalVariableSet(GV("why_"+IntegerToString((long)tk)),ex?1:2);
            GlobalVariableSet(GV("ind_"+IntegerToString((long)tk)),IbsNow(g_s[i].sym));
            if(trade.PositionClose(tk)) { closed++; scan+=StringFormat("\n• %s : %s → <b>SORTIE</b> (%s)",nm,ind,ex?"regle atteinte":"duree max"); }
            else scan+=StringFormat("\n• %s : sortie refusee (%s), nouvel essai demain",nm,Esc(trade.ResultRetcodeDescription()));
           }
         else scan+=StringFormat("\n• %s : en position, %s → on garde (jour %d/%d, sortie si %s)",nm,ind,held,InpMaxHoldDays,Esc(ExitRule(g_s[i])));
         continue;
        }
      if(!Signal(g_s[i],false)) { scan+=StringFormat("\n• %s : %s → pas de signal",nm,ind); continue; }
      if(!CanOpen()) { scan+=StringFormat("\n• %s : %s → signal, mais %s",nm,ind,BlockReason()); continue; }
      double a=AtrD1(g_s[i].sym);
      if(a>0 && Open(g_s[i],InpStopATR*a,"")) { opened++; scan+=StringFormat("\n• %s : %s → <b>ACHAT</b> (detail ci-dessus)",nm,ind); }
      else scan+=StringFormat("\n• %s : %s → signal, ordre non passe (spread, marge ou lot : voir le journal MT5)",nm,ind);
     }
   SendTg(StringFormat("<b>🔎 DECISION DU SOIR</b> · %s\n%d achat(s), %d sortie(s)%s\n%s",Stamp(),opened,closed,scan,AccountBlock()));
  }

void EnsureRiskMemo()   // garde en memoire la perte au stop de chaque position (pour les resultats en R)
  {
   for(int i=PositionsTotal()-1;i>=0;i--)
     {
      ulong tk=PositionGetTicket(i); if(tk==0 || !IsOurMagic(PositionGetInteger(POSITION_MAGIC))) continue;
      string k=GV("risk_"+IntegerToString((long)PositionGetInteger(POSITION_IDENTIFIER)));
      if(GlobalVariableCheck(k) || PositionGetDouble(POSITION_SL)<=0) continue;
      double loss=0; ENUM_ORDER_TYPE t=(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY)?ORDER_TYPE_BUY:ORDER_TYPE_SELL;
      if(OrderCalcProfit(t,PositionGetString(POSITION_SYMBOL),PositionGetDouble(POSITION_VOLUME),PositionGetDouble(POSITION_PRICE_OPEN),PositionGetDouble(POSITION_SL),loss))
         GlobalVariableSet(k,MathAbs(loss));
     }
  }

void NightLogic(int nowMin)
  {
   for(int i=0;i<g_n;i++)
     {
      if(g_s[i].fam!="night") continue;
      ulong tk=FindPos(g_s[i]);
      if(tk!=0)
        {
         datetime ot=(datetime)PositionGetInteger(POSITION_TIME);
         if(CalDay()>(long)(ot/86400) && nowMin>=g_nOut && nowMin<g_nIn) trade.PositionClose(tk);
         continue;
        }
      if(nowMin>=g_nIn && nowMin<g_nIn+5 && g_lastNightIn!=CalDay() && CanOpen())
        {
         MqlDateTime d; TimeToStruct(TimeCurrent(),d); if(d.day_of_week==5) continue;   // pas de nuit du vendredi (week-end)
         double a=AtrD1(g_s[i].sym); if(a>0 && Open(g_s[i],g_s[i].p1*a,"Position de nuit.")) g_lastNightIn=CalDay();
        }
     }
  }

void DailyReport()
  {
   if(InpDailyReportHour<0 || g_lastReport==CalDay()) return;
   MqlDateTime d; TimeToStruct(TimeCurrent(),d); if(d.hour!=InpDailyReportHour) return;
   g_lastReport=CalDay();
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   string state=g_haltAll?"⛔ BOT ARRETE (securite)":(g_targetHit?"🏁 objectif atteint":(g_haltDay?"⚠️ en pause pour aujourd'hui":"actif"));
   string next=(d.day_of_week==5)?"lundi":"demain";
   Notify(StringFormat("BILAN : jour %+.2f %%, challenge %+.2f %% / +%.0f %%, %d position(s), jours %d/%d",
                       Pct(eq-g_dayStart),Pct(eq-g_init),InpTargetPct,CountOurs(),g_tradeDays,InpMinTradingDays),
          StringFormat("<b>📊 BILAN DU JOUR</b> · %s\nEtat du bot : <b>%s</b>\n\n<b>Positions</b>%s\n%s\n\n"
                       "Prochaine decision : %s a <b>%s</b> (Paris). Garde MT5 ouvert de %s a %s, sinon le bot saute la decision (les stops restent actifs chez FTMO).",
                       Stamp(),state,PositionsBlock(),AccountBlock(),next,ParisHM(g_dec),ParisHM(g_dec-15),ParisHM(g_dec+15)));
  }

//---------------------------------------------------------------- evenements
int OnInit()
  {
   g_tester=(bool)MQLInfoInteger(MQL_TESTER);
   if(!ParseSlots()) { Print("Aucune strategie valide dans InpSlots"); return INIT_PARAMETERS_INCORRECT; }
   g_dec=HM(InpDecisionTime); g_nIn=HM(InpNightEntry); g_nOut=HM(InpNightExit);
   if(g_dec<0 || g_nIn<0 || g_nOut<0) return INIT_PARAMETERS_INCORRECT;
   double bal=AccountInfoDouble(ACCOUNT_BALANCE);
   g_init=(InpInitialBalance>0)?InpInitialBalance:bal; g_dayStart=bal; g_dayId=DayId();
   if(!g_tester && GlobalVariableCheck(GV("init")))
     {
      if(InpInitialBalance<=0) g_init=GlobalVariableGet(GV("init"));
      g_haltAll=GlobalVariableGet(GV("haltAll"))>0.5; g_targetHit=GlobalVariableGet(GV("target"))>0.5;
      g_tradeDays=(int)GlobalVariableGet(GV("tdays")); g_lastTradeDay=(long)GlobalVariableGet(GV("lastTD"));
      if((long)GlobalVariableGet(GV("dayId"))==g_dayId) { g_dayStart=GlobalVariableGet(GV("dayStart")); g_haltDay=GlobalVariableGet(GV("haltDay"))>0.5; }
     }
   SaveState();
   EventSetTimer(20);
   string list=""; for(int i=0;i<g_n;i++) list+=StringFormat("\n• <b>%s</b> (%s) : %s, risque %.2f %% par trade",Esc(Mkt(g_s[i].sym)),g_s[i].sym,Esc(EntryRule(g_s[i])),g_s[i].risk*InpRiskScale);
   EnsureRiskMemo();
   Notify(StringFormat("Bot demarre : %d strategies, capital de depart %.0f $, challenge %+.2f %%, objectif +%.0f %%.",g_n,g_init,Pct(bal-g_init),InpTargetPct),
          StringFormat("<b>🤖 BOT DEMARRE</b> · %s\nCompte %I64d (%s)\n\n<b>Strategies</b>%s\n\n<b>Regles</b> : decision chaque soir de semaine a <b>%s</b> (Paris), %d positions max, stop a %.0f ATR, sortie par regle ou apres %d jours.\n"
                       "<b>Garde-fous</b> : pause du jour a -%.1f %%, arret total a -%.1f %%, arret a l'objectif +%.0f %%.\n\n<b>Positions</b>%s\n%s",
                       Stamp(),AccountInfoInteger(ACCOUNT_LOGIN),Esc(AccountInfoString(ACCOUNT_SERVER)),list,ParisHM(g_dec),InpMaxOpen,InpStopATR,InpMaxHoldDays,
                       InpSafety*InpDailyLossPct,InpSafety*InpMaxLossPct,InpTargetPct,PositionsBlock(),AccountBlock()));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }

void Step()
  {
   if(DayId()!=g_dayId) NewDay();
   Guard(); CloseHelper(); MinDaysHelper();
   if(g_haltAll) return;
   int now=NowMin();
   NightLogic(now);
   if(now>=g_dec && now<g_dec+8 && g_lastDecDay!=CalDay())
     {
      MqlDateTime d; TimeToStruct(TimeCurrent(),d);
      // La decision du jour n'est consommee que si le bot a vraiment le droit de trader (bouton Algo + case du bot),
      // sinon elle sera retentee au prochain passage dans la fenetre (bug du 30 nov. : decision perdue, Algo encore coupe).
      bool canTrade=g_tester || (TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) && MQLInfoInteger(MQL_TRADE_ALLOWED));
      if(d.day_of_week>=1 && d.day_of_week<=5 && canTrade) { g_lastDecDay=CalDay(); DailyDecision(); }
     }
   DailyReport();
   if(!g_tester)
     {
      double eq=AccountInfoDouble(ACCOUNT_EQUITY);
      Comment(StringFormat("FTMO Quant Desk | %d strategies | init %.0f | jour %+.2f%% (pause a -%.1f%%) | total %+.2f%% (arret a -%.1f%%, objectif +%.0f%%)\npositions %d/%d | jours de trading %d/%d | %s",
              g_n,g_init,Pct(eq-g_dayStart),InpSafety*InpDailyLossPct,Pct(eq-g_init),InpSafety*InpMaxLossPct,InpTargetPct,
              CountOurs(),InpMaxOpen,g_tradeDays,InpMinTradingDays,g_haltAll?"ARRETE":(g_targetHit?"OBJECTIF ATTEINT":(g_haltDay?"pause du jour":"actif"))));
     }
  }

void OnTimer() { Step(); }
void OnTick()  { if(g_tester) Step(); }

void OnTradeTransaction(const MqlTradeTransaction &tr,const MqlTradeRequest &rq,const MqlTradeResult &rs)
  {
   if(tr.type!=TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(tr.deal)) return;
   long mg=HistoryDealGetInteger(tr.deal,DEAL_MAGIC); if(!IsOurMagic(mg)) return;
   long en=HistoryDealGetInteger(tr.deal,DEAL_ENTRY);
   if(en==DEAL_ENTRY_IN)
     { if(g_lastTradeDay!=g_dayId) { g_lastTradeDay=g_dayId; g_tradeDays++; } }
   else if(mg!=HELPER_MAGIC)
     {
      string sym=HistoryDealGetString(tr.deal,DEAL_SYMBOL); long pid=HistoryDealGetInteger(tr.deal,DEAL_POSITION_ID);
      double p=HistoryDealGetDouble(tr.deal,DEAL_PROFIT)+HistoryDealGetDouble(tr.deal,DEAL_SWAP)+HistoryDealGetDouble(tr.deal,DEAL_COMMISSION);
      double swp=HistoryDealGetDouble(tr.deal,DEAL_SWAP), xp=HistoryDealGetDouble(tr.deal,DEAL_PRICE); datetime xt=(datetime)HistoryDealGetInteger(tr.deal,DEAL_TIME);
      double ep=0; datetime et=0;
      if(HistorySelectByPosition(pid))
         for(int i=0;i<HistoryDealsTotal();i++)
           { ulong d=HistoryDealGetTicket(i); if(HistoryDealGetInteger(d,DEAL_ENTRY)==DEAL_ENTRY_IN) { ep=HistoryDealGetDouble(d,DEAL_PRICE); et=(datetime)HistoryDealGetInteger(d,DEAL_TIME); break; } }
      string kR=GV("risk_"+IntegerToString(pid)), kW=GV("why_"+IntegerToString(pid)), kI=GV("ind_"+IntegerToString(pid));
      double risk=GlobalVariableCheck(kR)?GlobalVariableGet(kR):0;
      long rsn=HistoryDealGetInteger(tr.deal,DEAL_REASON);
      string why;
      if(rsn==DEAL_REASON_SL) why="stop loss touche";
      else if(g_closeWhy!="") why=g_closeWhy;
      else if(GlobalVariableCheck(kW)) why=(GlobalVariableGet(kW)<1.5)?StringFormat("regle de sortie atteinte (IBS %.2f)",GlobalVariableCheck(kI)?GlobalVariableGet(kI):-1):StringFormat("duree max (%d jours) atteinte",InpMaxHoldDays);
      else why="fermeture manuelle ou par le serveur";
      double days=(et>0)?(double)(xt-et)/86400.0:0;
      string rtxt=(risk>0)?StringFormat(" · %+.2f R",p/risk):"";
      Notify(StringFormat("CLOTURE %s : %+.2f $ (%s). Challenge %+.2f %%.",Mkt(sym),p,why,Pct(AccountInfoDouble(ACCOUNT_BALANCE)-g_init)),
             StringFormat("<b>%s CLOTURE · %s</b>\n%s · %s\n\n<b>Resultat</b> : <b>%+.2f $</b>%s · %+.2f %% du capital (dont swap %+.2f $)\n"
                          "<b>Entree</b> %s → <b>sortie</b> %s · tenue %.1f jour(s)\n<b>Raison</b> : %s\n%s",
                          p>=0?"✅":"🔴",Esc(Mkt(sym)),sym,Stamp(),p,rtxt,Pct(p),swp,Px(sym,ep),Px(sym,xp),days,Esc(why),AccountBlock()));
      if(!PositionSelectByTicket(pid)) { GlobalVariableDel(kR); GlobalVariableDel(kW); GlobalVariableDel(kI); }
     }
   SaveState();
  }
//+------------------------------------------------------------------+

