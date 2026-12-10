# Sanoq boti

Botingizga `@kimdir_bot 100` deb yozasiz — u sizning akkauntingizdan `@kimdir_bot` ga
`1`, `2`, `3` ... `100` ni **har birini alohida xabar** qilib yuboradi.

> Telegram qoidasiga ko'ra bot boshqa botga yoza olmaydi. Shuning uchun xabarlar
> **sizning akkauntingizdan** ketadi, botingiz esa boshqaruv pulti.

## 1. Kerakli narsalar
1. **API_ID va API_HASH** — https://my.telegram.org → *API development tools* → ilova yarating.
2. **BOT_TOKEN** — @BotFather → `/newbot`.
3. **OWNER_ID** — @userinfobot ga yozing, u ID raqamingizni beradi.

## 2. O'rnatish (Windows)
Python 3.10+ o'rnatilgan bo'lsin (python.org). Papkada:
```
pip install -r requirements.txt
copy .env.example .env
```
`.env` faylini ochib, o'z qiymatlaringizni yozing.

## 3. Ishga tushirish
```
python bot.py
```
Birinchi marta telefon raqamingiz va Telegram yuborgan kodni so'raydi (2FA parol bo'lsa uni ham).
Keyin `user_session.session` fayli paydo bo'ladi — qayta so'ramaydi.
**Bu faylni hech kimga bermang** — u akkauntingizga to'liq kirish huquqi.

## 4. Ishlatish (botingizda)
- `@kimdir_bot 100` — darhol boshlaydi
- yoki `@kimdir_bot`, keyin `100`
- `/status` — nechtasi yuborildi
- `/stop` — to'xtatish

## 5. Doim ishlab turishi uchun
Bot kompyuter yoqiq va `python bot.py` ishlab turgan paytda ishlaydi.
24/7 kerak bo'lsa, arzon VPS (Linux server) ga qo'ying va systemd bilan ishga tushiring:

```
# /etc/systemd/system/sanoqbot.service
[Unit]
Description=Sanoq bot
After=network-online.target

[Service]
WorkingDirectory=/root/sanoqbot
ExecStart=/usr/bin/python3 bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
```
systemctl enable --now sanoqbot
```
(Avval serverda bir marta `python3 bot.py` ni qo'lda ishga tushirib, kod bilan kiring.)

## Ehtiyot bo'ling
- Juda tez va juda ko'p xabar yuborsangiz Telegram `FloodWait` beradi (bot avtomatik kutadi)
  yoki akkauntni vaqtincha cheklashi mumkin. `DELAY` ni 1–2 soniyadan kam qilmang.
