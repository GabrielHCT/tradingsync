//+------------------------------------------------------------------+
//| TradingSync_Exporter.mq4                                         |
//+------------------------------------------------------------------+
#property strict

input string AccountId = "gabriel_fbs_mt4";
input string UserId = "gabriel";
input string Corretora = "FBS";
input int ExportEverySeconds = 60;
input int HistoryDays = 30;

datetime lastExport = 0;

string FileName(){ return "TradingSync_" + AccountId + ".csv"; }
string Dt(datetime t){ return TimeToString(t, TIME_DATE|TIME_SECONDS); }

void WriteHeader(int h)
{
   FileWrite(h,"tipo_registro","account_id","user_id","corretora","data_hora","balance","equity","profit_aberto","margem","margem_livre","ticket","position_id","data_abertura","data_fechamento","data_operacao","ativo","tipo","lote","preco","preco_abertura","preco_atual","sl","tp","lucro","swap","comissao","valor","magic","comentario");
}

void ExportAccount(int h)
{
   FileWrite(h,"CONTA",AccountId,UserId,Corretora,Dt(TimeCurrent()),DoubleToString(AccountBalance(),2),DoubleToString(AccountEquity(),2),DoubleToString(AccountProfit(),2),DoubleToString(AccountMargin(),2),DoubleToString(AccountFreeMargin(),2),"","","","","","","","","","","","","","","","","","","");
}

void ExportOpenPositions(int h)
{
   for(int i=0;i<OrdersTotal();i++)
   {
      if(!OrderSelect(i,SELECT_BY_POS,MODE_TRADES)) continue;
      string tipo="OTHER";
      if(OrderType()==OP_BUY) tipo="BUY";
      if(OrderType()==OP_SELL) tipo="SELL";
      if(tipo=="OTHER") continue;
      FileWrite(h,"POSICAO",AccountId,UserId,Corretora,Dt(TimeCurrent()),"","","","","",IntegerToString(OrderTicket()),IntegerToString(OrderTicket()),Dt(OrderOpenTime()),"","",OrderSymbol(),tipo,DoubleToString(OrderLots(),2),"",DoubleToString(OrderOpenPrice(),Digits),DoubleToString(MarketInfo(OrderSymbol(),MODE_BID),Digits),DoubleToString(OrderStopLoss(),Digits),DoubleToString(OrderTakeProfit(),Digits),DoubleToString(OrderProfit(),2),DoubleToString(OrderSwap(),2),DoubleToString(OrderCommission(),2),"",IntegerToString(OrderMagicNumber()),OrderComment());
   }
}

void ExportHistory(int h)
{
   datetime since=TimeCurrent()-HistoryDays*86400;
   for(int i=0;i<OrdersHistoryTotal();i++)
   {
      if(!OrderSelect(i,SELECT_BY_POS,MODE_HISTORY)) continue;
      if(OrderCloseTime()<since) continue;
      string tipo="OTHER";
      if(OrderType()==OP_BUY) tipo="BUY";
      if(OrderType()==OP_SELL) tipo="SELL";
      if(tipo=="BUY" || tipo=="SELL")
      {
         FileWrite(h,"OPERACAO",AccountId,UserId,Corretora,Dt(TimeCurrent()),"","","","","",IntegerToString(OrderTicket()),"",Dt(OrderOpenTime()),Dt(OrderCloseTime()),"",OrderSymbol(),tipo,DoubleToString(OrderLots(),2),DoubleToString(OrderClosePrice(),Digits),"","","","",DoubleToString(OrderProfit(),2),DoubleToString(OrderSwap(),2),DoubleToString(OrderCommission(),2),"",IntegerToString(OrderMagicNumber()),OrderComment());
      }
      else
      {
         FileWrite(h,"BALANCE",AccountId,UserId,Corretora,Dt(TimeCurrent()),"","","","","",IntegerToString(OrderTicket()),"","","",Dt(OrderCloseTime()),"","BALANCE","","","","","","","","","",DoubleToString(OrderProfit(),2),IntegerToString(OrderMagicNumber()),OrderComment());
      }
   }
}

void ExportAll()
{
   int h=FileOpen(FileName(),FILE_CSV|FILE_WRITE,';');
   if(h==INVALID_HANDLE){ Print("TradingSync erro arquivo: ",GetLastError()); return; }
   WriteHeader(h); ExportAccount(h); ExportOpenPositions(h); ExportHistory(h); FileClose(h);
   Print("TradingSync exportado: ",FileName());
}

int OnInit(){ ExportAll(); lastExport=TimeCurrent(); return(INIT_SUCCEEDED); }
void OnTick(){ if(TimeCurrent()-lastExport>=ExportEverySeconds){ ExportAll(); lastExport=TimeCurrent(); } }
