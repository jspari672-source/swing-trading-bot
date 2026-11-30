import time
import requests
import yfinance as yf
import pandas as pd

# ==========================================
# 1. SETTINGS (Yahan apni details daalein)
# ==========================================
TELEGRAM_BOT_TOKEN = "9024082931:AAEvWcndG_Q44fcbPg__qyZu_M4gh8yy9E"  # BotFather se naya le lein
TELEGRAM_CHAT_ID = "8614440597"

# TRADING_MODE: "PAPER" (Fake trade) ya "LIVE" (Real trade)
TRADING_MODE = "PAPER" 

CAPITAL = 100000          # Aapki Total Capital
MAX_RISK_PER_TRADE = 1.5  # 1.5% risk per trade

# Swing Trading ke liye Top Liquid Stocks
STOCK_LIST = [
    "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", 
    "SBIN", "TATAMOTORS", "ITC", "LT", "AXISBANK",
    "BAJFINANCE", "MARUTI", "SUNPHARMA", "TITAN", "ASIANPAINT"
]

# ==========================================
# 2. SIGNAL ENGINE (Stock Scan Karne Ke Liye)
# ==========================================
def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))

def get_swing_signal(symbol):
    try:
        # 1 saal ka data trend confirm karne ke liye
        df = yf.download(f"{symbol}.NS", period="1y", interval="1d", progress=False)
        if df.empty or len(df) < 50:
            return None
        
        df['RSI'] = calculate_rsi(df['Close'], 14)
        df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
        df['Volume_Avg'] = df['Volume'].rolling(window=20).mean()
        
        latest = df.iloc[-1]
        close = float(latest['Close'])
        rsi = float(latest['RSI'])
        ema_20 = float(latest['EMA_20'])
        ema_50 = float(latest['EMA_50'])
        volume = float(latest['Volume'])
        vol_avg = float(latest['Volume_Avg'])
        
        # --- ADVANCE BUY CONDITION (Fake Signal Filter) ---
        if (ema_20 > ema_50) and (40 < rsi < 65) and (volume > (vol_avg * 1.5)) and (close > ema_20):
            target = close * 1.04  # 4% Target
            sl = close * 0.985     # 1.5% Stop Loss
            
            return {
                "symbol": symbol,
                "action": "BUY (Swing 1-4 Days)",
                "price": round(close, 2),
                "sl": round(sl, 2),
                "target": round(target, 2),
                "rsi": round(rsi, 2),
                "reason": "Strong Volume + Uptrend"
            }
        return None
    except Exception:
        return None

# ==========================================
# 3. TELEGRAM & BROKER (Message & Order)
# ==========================================
def send_telegram_msg(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}
    try:
        requests.post(url, data=payload, timeout=10)
    except Exception as e:
        print("Telegram Error:", e)

def execute_trade(signal, quantity):
    if TRADING_MODE == "PAPER":
        print(f"\n✅ [PAPER TRADE] {signal['action']} {signal['symbol']} | Qty: {quantity} | Price: ₹{signal['price']}")
        print(f"🛑 SL: ₹{signal['sl']} | 🎯 Target: ₹{signal['target']}\n")
        return {"status": "PAPER_SUCCESS"}
    
    elif TRADING_MODE == "LIVE":
        try:
            from kiteconnect import KiteConnect
            # Yahan apna Zerodha API Key aur Access Token daalein
            kite = KiteConnect(api_key="YOUR_API_KEY")
            kite.set_access_token("YOUR_ACCESS_TOKEN")
            
            order_id = kite.place_order(
                variety=kite.VARIETY_REGULAR, exchange="NSE", tradingsymbol=signal['symbol'],
                transaction_type=kite.TRANSACTION_TYPE_BUY, quantity=quantity,
                product=kite.PRODUCT_CNC, order_type=kite.ORDER_TYPE_MARKET
            )
            
            kite.place_gtt(
                trigger_type=kite.GTT_TYPE_OCO, tradingsymbol=signal['symbol'], exchange="NSE",
                trigger_values=[signal['sl'], signal['target']], last_price=signal['price'],
                orders=[
                    {"transaction_type": "SELL", "quantity": quantity, "price": signal['sl'], "order_type": "LIMIT", "product": "CNC"},
                    {"transaction_type": "SELL", "quantity": quantity, "price": signal['target'], "order_type": "LIMIT", "product": "CNC"}
                ]
            )
            return {"status": "LIVE_SUCCESS", "order_id": order_id}
        except Exception as e:
            return {"status": "ERROR", "msg": str(e)}

# ==========================================
# 4. MAIN LOOP (Bot Start Karne Ke Liye)
# ==========================================
def run_bot():
    print(f"🚀 Advance Swing Bot Started in {TRADING_MODE} mode...")
    
    while True:
        for symbol in STOCK_LIST:
            signal = get_swing_signal(symbol)
            
            if signal:
                # Quantity Calculation (Risk Management)
                risk_amount = CAPITAL * (MAX_RISK_PER_TRADE / 100)
                risk_per_share = abs(signal['price'] - signal['sl'])
                quantity = max(1, int(risk_amount / risk_per_share))
                
                # Telegram Message
                msg = f"""
🔥 <b>ADVANCE SWING SIGNAL</b> 🔥

📊 <b>Stock:</b> {signal['symbol']}
📈 <b>Action:</b> {signal['action']}
💰 <b>Buy Price:</b> ₹{signal['price']}
🎯 <b>Target:</b> ₹{signal['target']} (4%)
🛑 <b>Stop Loss:</b> ₹{signal['sl']} (1.5%)
📊 <b>RSI:</b> {signal['rsi']} | <b>Logic:</b> {signal['reason']}

⚙️ <b>Mode:</b> {TRADING_MODE}
"""
                send_telegram_msg(msg)
                print(f"Signal sent for {symbol}")
                
                # Trade Execute Karein
                result = execute_trade(signal, quantity)
                
                # Result Telegram par bhejein
                if result['status'] == "PAPER_SUCCESS":
                    send_telegram_msg(f"✅ <b>PAPER TRADE TAKEN</b>\nQty: {quantity}\n(No real money used)")
                elif result['status'] == "LIVE_SUCCESS":
                    send_telegram_msg(f"✅ <b>LIVE ORDER PLACED</b>\nOrder ID: {result['order_id']}\nQty: {quantity}")
                elif result['status'] == "ERROR":
                    send_telegram_msg(f"❌ <b>ORDER FAILED</b>\nError: {result['msg']}")
                
                time.sleep(60) # Ek signal ke baad gap
                
        print("Scan complete. Waiting 15 mins for next scan...")
        time.sleep(900) # Har 15 minute mein market scan karega

if __name__ == "__main__":
    run_bot()
