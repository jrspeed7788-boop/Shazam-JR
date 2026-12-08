# JR Shazam

Python (Flask) + Shazam kutubxonasi (shazamio) asosidagi musiqa topuvchi sayt.
Ro'yxatdan o'tish, kirish, topilgan qo'shiqlar tarixi bor.

## Ishga tushirish (VS Code terminalida)
1. Python 3.9+ va **ffmpeg** o'rnatilgan bo'lsin (audioni o'qish uchun kerak).
   - Windows: `winget install ffmpeg`  |  Mac: `brew install ffmpeg`  |  Linux: `sudo apt install ffmpeg`
2. Virtual muhit:
   ```
   python -m venv venv
   venv\Scripts\activate        # Mac/Linux: source venv/bin/activate
   pip install -r requirements.txt
   ```
3. Ishga tushirish:
   ```
   python app.py
   ```
4. Brauzerda oching: http://127.0.0.1:5000

Mikrofon faqat `localhost` yoki HTTPS da ishlaydi.
Ishlab chiqarishda `SECRET_KEY` muhit o'zgaruvchisini o'rnating.
