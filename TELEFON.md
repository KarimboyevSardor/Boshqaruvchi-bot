# Botni Android telefonda (Termux) ishlatish

Kod GitHub'dan olinadi. Keyin yangilash uchun botga **`/update`** yozish kifoya —
telefonga qo'l tekkizish shart emas.

## 1. Ilovalarni o'rnatish
**F-Droid** dan o'rnating (https://f-droid.org). Play Market'dagi Termux eskirgan va ishlamaydi.
- **Termux**
- **Termux:Boot** — telefon yonganda botni o'zi ishga tushiradi

O'rnatgandan keyin **Termux:Boot** ilovasini bir marta ochib yoping.

## 2. Telefon sozlamalari
- Sozlamalar → Ilovalar → **Termux** → Batareya → **Cheklanmagan**.
- **Termux:Boot** uchun ham xuddi shunday.
- Telefonni zaryadkaga va Wi-Fi'ga ulab qo'ying.

## 3. Termux'da o'rnatish
Buyruqlarni birma-bir yozing (har biridan keyin Enter).
`GITHUB_MANZIL` o'rniga omboringiz manzilini yozing (masalan `https://github.com/ism/sanoqbot.git`).

```
pkg update -y && pkg upgrade -y
pkg install -y python git termux-api
git clone GITHUB_MANZIL ~/sanoqbot
cd ~/sanoqbot
pip install -r requirements.txt
chmod +x run.sh
```

Ombor **yopiq (private)** bo'lsa, `git clone` login va parol so'raydi:
login — GitHub username, parol o'rniga — GitHub **token** (github.com → Settings → Developer settings →
Personal access tokens). Tokenni eslab qolishi uchun avval shuni yozing:
```
git config --global credential.helper store
```

## 4. .env faylini yaratish
`.env` GitHub'da yo'q (maxfiy). Telefonda yarating:
```
cp .env.example .env
nano .env
```
Qiymatlarni yozing, keyin **Ctrl+O**, Enter (saqlash), **Ctrl+X** (chiqish).

## 5. Kompyuterdagi botni to'xtating
Kompyuterdagi terminalda **Ctrl+C**. Bir vaqtda ikki joyda ishlamasin.

## 6. Botni doimiy ishlashga qo'yish
```
mkdir -p ~/.termux/boot
cp ~/sanoqbot/run.sh ~/.termux/boot/start-bot.sh
~/.termux/boot/start-bot.sh &
```
Telefon o'chib-yonsa ham bot o'zi ishga tushadi va yangi kodni tortib oladi.

## 7. Akkauntga kirish — Telegram botning o'zidan
Botingiz "🔐 akkauntga kirilmagan" deb yozadi. Botga:
1. `/login`
2. Telefon raqamingiz: `+998901234567`
3. Telegram'ga kelgan kod — **bo'shliq bilan**: `1 2 3 4 5`
   (bo'shliqsiz yozsangiz Telegram kodni bekor qiladi)
4. 2 bosqichli parol bo'lsa — parolni yuborasiz (bot xabarni darhol o'chiradi)

"✅ Kirildi" chiqsa — tayyor. Bu bir marta qilinadi.
Akkauntdan chiqish: `/logout`. Kirishni bekor qilish: `/cancel`.

## Yangilash
Kompyuterda kod o'zgarib GitHub'ga yuborilgach, botga yozing: **`/update`**
Bot yangi kodni yuklab, qayta ishga tushadi va "✅ Bot yangilandi" deb xabar beradi.

## Foydali buyruqlar
- Log'ni ko'rish: `tail -n 30 ~/sanoqbot/bot.log`
- To'xtatish: `pkill -f start-bot.sh; pkill -f bot.py`
- Qayta yoqish: `~/.termux/boot/start-bot.sh &`
