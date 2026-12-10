#!/data/data/com.termux/files/usr/bin/bash
# Botni ishga tushiradi. Har safar ishga tushishdan oldin GitHub'dan yangi kodni oladi.
# Bot to'xtasa (yoki /update dan keyin) 10 soniyadan keyin qayta yoqiladi.
cd "$HOME/sanoqbot" || exit 1
termux-wake-lock
while true; do
    echo "$(date) yangilanish tekshirilmoqda" >> bot.log
    git pull --ff-only >> bot.log 2>&1
    pip install -q -r requirements.txt >> bot.log 2>&1
    python bot.py >> bot.log 2>&1
    echo "$(date) bot to'xtadi, 10 soniyadan keyin qayta yoqiladi" >> bot.log
    sleep 10
done
