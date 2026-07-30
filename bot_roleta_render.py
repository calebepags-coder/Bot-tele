import math
import time
from collections import deque, Counter
import os

# Tenta importar as bibliotecas externas
try:
    import telebot
    import requests
    from flask import Flask, request
except ImportError:
    print("ERRO: Você precisa instalar 'pyTelegramBotAPI', 'requests' e 'Flask'!")
    # O código vai parar aqui se não estiverem instaladas

# ==========================================
# CONFIGURAÇÕES DO USUÁRIO
# ==========================================
# TOKEN do Telegram obtido do BotFather
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "SEU_TOKEN_DO_TELEGRAM_AQUI")
# URL do seu serviço no Render (será gerada após o deploy)
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "SUA_WEBHOOK_URL_AQUI")

CHAT_ID = None 

# ==========================================
# MOTOR PROBABILÍSTICO (VERSÃO PURA - SEM NUMPY)
# ==========================================
class RouletteEngine:
    def __init__(self, history_size=100):
        self.history = deque(maxlen=history_size)
        self.vermelhos = [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36]
        self.p_teorica = 18/37

    def add_number(self, n):
        self.history.append(n)

    def get_color(self, n):
        if n == 0: return 'VERDE'
        return 'VERMELHO' if n in self.vermelhos else 'PRETO'

    def calculate_metrics(self):
        if len(self.history) < 10:
            return None
        
        n = len(self.history)
        counts = Counter([self.get_color(x) for x in self.history])
        
        metrics = {}
        for cor in ['VERMELHO', 'PRETO']:
            obs = counts.get(cor, 0)
            exp = n * self.p_teorica
            desvio = math.sqrt(n * self.p_teorica * (1 - self.p_teorica))
            if desvio == 0: desvio = 1 # Evita divisão por zero em casos raros
            z = (obs - exp) / desvio
            metrics[f'z_{cor}'] = z

        alpha_v, beta_v = 18, 19
        for x in self.history:
            if self.get_color(x) == 'VERMELHO': alpha_v += 1
            else: beta_v += 1
        
        metrics['prob_vermelho'] = (alpha_v / (alpha_v + beta_v)) * 100
        metrics['prob_preto'] = 100 - metrics['prob_vermelho'] - (1/37*100)
        
        return metrics

# ==========================================
# INTEGRAÇÃO TELEGRAM (WEBHOOKS)
# ==========================================
bot = telebot.TeleBot(TOKEN)
engine = RouletteEngine()
app = Flask(__name__)

def get_emoji(n):
    if n == 0: return '🟢'
    vermelhos = [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36]
    return '🔴' if n in vermelhos else '⚫'

@bot.message_handler(commands=['start'])
def send_welcome(message):
    global CHAT_ID
    CHAT_ID = message.chat.id
    bot.reply_to(message, "🚀 *Bot Roleta Expert Ativo!*\nEnvie o número que saiu na roleta para eu analisar.", parse_mode='Markdown')

@bot.message_handler(func=lambda message: True)
def receber_numero(message):
    global CHAT_ID
    CHAT_ID = message.chat.id
    try:
        num = int(message.text)
        if 0 <= num <= 36:
            analisar_e_alertar(num)
        else:
            bot.reply_to(message, "Por favor, envie um número entre 0 e 36.")
    except ValueError:
        bot.reply_to(message, "Envie apenas o número que saiu na roleta.")

def analisar_e_alertar(novo_numero):
    engine.add_number(novo_numero)
    metrics = engine.calculate_metrics()
    
    emoji = get_emoji(novo_numero)
    cor = engine.get_color(novo_numero)
    
    msg = f"{emoji} *Número:* {novo_numero} ({cor})\n\n"
    
    if metrics:
        msg += f"📊 *Análise Estatística:*\n"
        msg += f"Prob. Vermelho: {metrics['prob_vermelho']:.1f}%\n"
        msg += f"Prob. Preto: {metrics['prob_preto']:.1f}%\n"
        msg += f"Z-Score Vermelho: {metrics['z_vermelho']:.2f}\n"
        msg += f"Z-Score Preto: {metrics['z_preto']:.2f}\n\n"

        # SINAL DE ALERTA (Z-Score baixo = cor atrasada)
        if metrics['z_vermelho'] < -1.65:
            msg += "🔥 *SINAL: ENTRAR NO VERMELHO!*"
        elif metrics['z_preto'] < -1.65:
            msg += "🔥 *SINAL: ENTRAR NO PRETO!*"
    else:
        msg += f"Aguardando mais {10 - len(engine.history)} números para análise."
    
    bot.send_message(CHAT_ID, msg, parse_mode='Markdown')

@app.route('/')
def index():
    return 'Bot de Roleta está rodando!'

@app.route(f'/{TOKEN}', methods=['POST'])
def webhook():
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        update = telebot.types.Update.de_json(json_string)
        bot.process_new_updates([update])
        return '!', 200
    else:
        return 'Content-Type must be application/json', 403

if __name__ == '__main__':
    # Configura o webhook na inicialização
    bot.remove_webhook()
    time.sleep(1)
    bot.set_webhook(url=f"{WEBHOOK_URL}/{TOKEN}")
    print(f"Webhook configurado para: {WEBHOOK_URL}/{TOKEN}")
    
    # Inicia o servidor Flask
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
