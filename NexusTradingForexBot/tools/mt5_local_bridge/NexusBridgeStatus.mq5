// Nexus Local Bridge Status — read-only chart monitor; it never sends trade requests.
#property strict
#property version   "0.1"
#property description "Displays the local Nexus bridge heartbeat for this MT5 terminal. No trading functions."

input int InpRefreshSeconds = 2;
input int InpStaleAfterSeconds = 10;

string STATUS_FILE = "Nexus\\bridge_status.txt";

int OnInit()
  {
   EventSetTimer(MathMax(1, InpRefreshSeconds));
   Comment("Nexus local bridge monitor\nWaiting for a terminal-specific heartbeat…");
   RefreshStatus();
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   Comment("");
  }

void OnTimer()
  {
   RefreshStatus();
  }

void RefreshStatus()
  {
   if(!FileIsExist(STATUS_FILE))
     {
      Comment("NEXUS BRIDGE: WAITING\nNo local heartbeat file found.\nExpected: MQL5\\Files\\Nexus\\bridge_status.txt");
      return;
     }

   int handle = FileOpen(STATUS_FILE, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(handle == INVALID_HANDLE)
     {
      Comment("NEXUS BRIDGE: STATUS FILE BUSY\nRetrying shortly…");
      return;
     }
   string line = FileReadString(handle);
   FileClose(handle);

   string fields[];
   ushort separator = StringGetCharacter("|", 0);
   int count = StringSplit(line, separator, fields);
   if(count < 7)
     {
      Comment("NEXUS BRIDGE: INVALID STATUS\nNo trading action is performed.");
      return;
     }

   string state = fields[0];
   string mode = fields[1];
   string broker = fields[2];
   string server = fields[3];
   string login = fields[4];
   string symbols = fields[5];
   long heartbeat = (long)StringToInteger(fields[6]);
   long age = (long)TimeGMT() - heartbeat;

   if(heartbeat <= 0 || age < -5 || age > InpStaleAfterSeconds)
     {
      Comment("NEXUS BRIDGE: STALE / DISCONNECTED\nLast heartbeat age: ", age, " sec\nNo trading action is performed.");
      return;
     }

   string headline = "NEXUS LOCAL BRIDGE: ";
   if(state == "CONNECTED_UNAPPROVED")
      headline += "CONNECTED · READ ONLY / APPROVAL PENDING";
   else if(state == "BLOCKED_NON_DEMO_ACCOUNT")
      headline += "BLOCKED · NON-DEMO ACCOUNT";
   else
      headline += state;

   Comment(headline,
           "\nBroker: ", broker,
           "\nServer: ", server,
           "\nAccount: ", login,
           "\nTradeable symbols: ", symbols,
           "\nMode: ", mode,
           "\nHeartbeat age: ", age, " sec",
           "\nMonitor only — no orders are submitted.");
  }
