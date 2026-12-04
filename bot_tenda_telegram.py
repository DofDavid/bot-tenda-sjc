import asyncio, json, os, re, hashlib, requests
from datetime import datetime
from playwright.async_api import async_playwright

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = "-1005667295242"
CIDADE = "São José dos Campos"
LOJA = "São José dos Campos"
URL = "https://www.tendaatacado.com.br/ofertas-de-loja"
ARQUIVO_CONTROLE = "ultimo_folheto.json"

def enviar_telegram(mensagem, foto_url=None):
    try:
        if foto_url:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto",
                data={"chat_id": CHAT_ID, "caption": mensagem, "parse_mode": "Markdown"},
                params={"photo": foto_url}, timeout=30
            )
        else:
            r = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                json={"chat_id": CHAT_ID, "text": mensagem, "parse_mode": "Markdown"}, timeout=30
            )
        print(f"Telegram: {r.status_code}")
        return r.ok
    except Exception as e:
        print(f"Erro Telegram: {e}")
        return False

async def buscar_folheto():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = await browser.new_page(user_agent="Mozilla/5.0")
        await page.goto(URL, timeout=60000)
        await page.wait_for_timeout(6000)
                # Tenta selecionar cidade/loja, mas se não achar, continua mesmo assim
        try:
            await page.get_by_text("Selecione uma cidade").first.click(timeout=8000)
            await page.wait_for_timeout(1500)
            await page.get_by_text(CIDADE).first.click(timeout=8000)
            await page.wait_for_timeout(3000)
        except:
            print("Cidade já estava selecionada ou botão mudou, continuando...")
        try:
            await page.get_by_text("Selecione uma loja").first.click(timeout=8000)
            await page.wait_for_timeout(1500)
            await page.get_by_text(LOJA).nth(1).click(timeout=8000)
            await page.wait_for_timeout(5000)
        except:
            print("Loja já estava selecionada ou botão mudou, continuando...")
        await page.wait_for_timeout(4000)
        texto = await page.inner_text("body")
        try:
            await page.locator("text=Ofertas da Semana").first.click(timeout=8000)
            await page.wait_for_timeout(5000)
        except:
            pass
        fotos = await page.evaluate("""() => {
            return Array.from(document.querySelectorAll('img')).map(i => i.src).filter(s => s.includes('http') && s.length > 80)
        }""")
        fotos = list(dict.fromkeys(fotos))
        validade = re.search(r"Válido de (.*?)\n|Válido de (.*?) a (.*?)\n", texto)
        validade_txt = validade.group(0).strip() if validade else "03/12 a 06/12"
        await browser.close()
        return {"validade": validade_txt, "hash": hashlib.md5(texto.encode()).hexdigest()[:10], "fotos": fotos[:4], "data": datetime.now().strftime("%d/%m/%Y %H:%M")}

def verificar(modo="manha"):
    print(f"Verificando... modo={modo}")
    novo = asyncio.run(buscar_folheto())
    antigo = json.load(open(ARQUIVO_CONTROLE)) if os.path.exists(ARQUIVO_CONTROLE) else None
    if modo == "manha":
        if not antigo or antigo["hash"] != novo["hash"]:
            json.dump(novo, open(ARQUIVO_CONTROLE, "w"), ensure_ascii=False, indent=2)
            msg = f"🎉 *FOLHETO NOVO - TENDA SJC!*\n\n📍 Av. Andrômeda, 200\n📅 *{novo['validade']}*\n\n👇 *Página 1 - Ofertas do dia*"
            enviar_telegram(msg, foto_url=novo['fotos'][0] if novo['fotos'] else None)
            titulos = ["Página 2 - Natal 🎄", "Página 3 - Select", "Página 4 - Bebidas + Limpeza"]
            for i, titulo in enumerate(titulos):
                if i+1 < len(novo['fotos']):
                    enviar_telegram(f"*{titulo}*", foto_url=novo['fotos'][i+1])
            return True
        else:
            print("Sem mudança.")
            return False
    else:
        if antigo and antigo["hash"] != novo["hash"]:
            json.dump(novo, open(ARQUIVO_CONTROLE, "w"), ensure_ascii=False, indent=2)
            enviar_telegram(f"⚠️ *ATUALIZAÇÃO DA TARDE!*\n\nO folheto mudou!\n📅 Nova validade: *{novo['validade']}*", foto_url=novo['fotos'][0] if novo['fotos'] else None)
        else:
            enviar_telegram(f"☀️ *Lembrete da tarde - Tenda SJC*\n\nFolheto de hoje ainda vale:\n📅 *{novo['validade']}*\n📍 Av. Andrômeda, 200")
        return True

if __name__ == "__main__":
    import sys
    modo = sys.argv[1] if len(sys.argv) > 1 else "manha"
    verificar(modo)
