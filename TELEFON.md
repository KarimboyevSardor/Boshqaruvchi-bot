# Botni Android telefonda (Termux) ishlatish

## 1. Ilovalarni o'rnatish
**F-Droid** dan o'rnating (https://f-droid.org). Play Market'dagi Termux eskirgan va ishlamaydi.
- **Termux**
- **Termux:Boot** — telefon yonganda botni o'zi ishga tushiradi

O'rnatgandan keyin **Termux:Boot** ilovasini bir marta ochib yoping.

## 2. Telefon sozlamalari
- Sozlamalar → Ilovalar → **Termux** → Batareya → **Cheklanmagan** (optimizatsiyani o'chiring).
- **Termux:Boot** uchun ham xuddi shunday qiling.
- Telefonni zaryadkaga va Wi-Fi'ga ulab qo'ying.

## 3. Fayllarni telefonga o'tkazish
Kompyuterdan telefonning **Download** papkasiga USB orqali shu 4 faylni tashlang:
- `bot.py`
- `requirements.txt`
- `.env`
- `run.sh`

`user_session.session` faylini **o'tkazmang** — telefonda qaytadan kirasiz (bitta sessiya ikki joyda ishlasa, Telegram uni o'chirib yuborishi mumkin).

## 4. Termux'da o'rnatish
Termux'ni ochib, buyruqlarni birma-bir yozing (har biridan keyin Enter):

```
pkg update -y && pkg upgrade -y
pkg install -y python termux-api
termux-setup-storage
```
(Fayllarga ruxsat so'rasa — **Ruxsat berish**.)

```
mkdir -p ~/sanoqbot
cp ~/storage/downloads/bot.py ~/storage/downloads/requirements.txt ~/storage/downloads/.env ~/storage/downloads/run.sh ~/sanoqbot/
cd ~/sanoqbot
pip install -r requirements.txt
chmod +x run.sh
```

## 5. Kompyuterdagi botni to'xtating
Kompyuterdagi terminalda **Ctrl+C** bosing. Bir vaqtda ikki joyda ishlamasin.

## 6. Telefonda birinchi marta kirish
```
python bot.py
```
Telefon raqam va kodni kiriting. `Ishga tushdi...` chiqqach, **Ctrl+C** bilan to'xtating
(Termux klaviaturasidagi CTRL tugmasi, keyin C).

## 7. Doimiy ishlashga qo'yish
```
mkdir -p ~/.termux/boot
cp ~/sanoqbot/run.sh ~/.termux/boot/start-bot.sh
~/.termux/boot/start-bot.sh &
```
Endi bot ishlayapti, telefon o'chib-yonsa ham o'zi qayta ishga tushadi.
Termux bildirishnomasida "wake lock held" ko'rinsa — hammasi joyida.

## Foydali buyruqlar
- Log'ni ko'rish: `tail -n 30 ~/sanoqbot/bot.log`
- To'xtatish: `pkill -f run.sh; pkill -f bot.py`
- Qayta yoqish: `~/.termux/boot/start-bot.sh &`
