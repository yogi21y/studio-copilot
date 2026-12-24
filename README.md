# Studio Copilot

צ'אט עם סוכן בינה מלאכותית לעסק צילום קטן: יוגב ושני עוזרים שואלים על פניות, חבילות ומחירים, והסוכן עונה מתוך הנתונים ורושם תזכורות מעקב. כל הנתונים בריפו מדומים.

הפרויקט נבנה כבונוס למטלת שיעור 8 בקורס מטמיעי AI (Agentic Engineering), לפי ארבעת השלבים הראשונים של המצגת. השלב החמישי, העלאה לאוויר (deploy), שייך לשיעור הבא.

## ארבעת השלבים, והקבצים שכל שלב הפך אליהם

| שלב | שאלה | קבצים |
|---|---|---|
| 1. עיצוב (design) | מה, בשביל מי, כמה, כמה מהר | [spec.md](spec.md), סעיפים 1–4 ב-[architecture.md](architecture.md) |
| 2. מיקום (place) | איפה כל חלק רץ, כמה משאבים, הגבלות וסודות | סעיפים 5–8 ב-[architecture.md](architecture.md), [.env.example](.env.example) |
| 3. ניהול (manage) | איך העבודה זזה | [practice.md](practice.md), [CLAUDE.md](CLAUDE.md), [docs/tickets.md](docs/tickets.md), הלוח בגיטהאב (Projects), ענפים ובקשות מיזוג |
| 4. בדיקות והערכות (test/eval) | מה מוכיח ששום דבר לא נשבר | [tests/](tests), [evals/](evals), [.github/workflows/ci.yml](.github/workflows/ci.yml) |

## הרצה מקומית (Windows, PowerShell)

```powershell
Copy-Item .env.example .env
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m app.chat
```

בקובץ .env צריך למלא APP_PASSWORD ו-ANTHROPIC_API_KEY. הקובץ לא נכנס לגיט.

## בדיקות והערכות

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m evals.run
```

1. **בדיקות** בודקות את מה שדטרמיניסטי: הכלים, הכפילויות, ההגבלות, העלות ולולאת הסוכן עם מודל מזויף. הן רצות בלי מפתח ובלי רשת, בשנייה.
2. **הערכות** בודקות את הסוכן מול המודל האמיתי: האם קרא לכלי הנכון, האם המציא מספר, האם סירב למחיקה. כל הרצה מוסיפה שורה ל-[evals/history.csv](evals/history.csv). ההרצה עולה סנטים.
3. **השער** ב-GitHub Actions מריץ את הבדיקות בכל בקשת מיזוג, ואת ההערכות רק כשמוגדר מפתח בהגדרות הסודות של הריפו.

## מבנה

```
app/            config.py, db.py, tools.py (3 כלים), agent.py (הלולאה), limits.py, costs.py, chat.py
app/prompts/    system.md — ההנחיה של הסוכן
data/           leads.csv, packages.csv — נתונים מדומים, לקריאה בלבד
tests/          pytest, המודל מזויף
evals/          cases.yaml, run.py, history.csv
docs/           tickets.md
scripts/        create_issues.sh — יוצר את הכרטיסים בגיטהאב
```
