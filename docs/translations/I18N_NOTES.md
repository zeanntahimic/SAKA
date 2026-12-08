# SAKA translations (add this section to CLAUDE.md or keep beside it)

Files: `app/src/i18n/en.json` and `app/src/i18n/ceb.json` (same keys in both).
Since 6 Dec 2026 these ARE the app's files: the team's 350 keys come first, unchanged; after them come
204 keys the screens need that the team file did not have (marked "yes" in the last column of
`cebuano_review.csv`). Values from the database or backend (crop type, harvest time group, weather
result, storm advice) are turned into keys by `app/src/i18n/keys.ts`.
Cebuano was written by Claude and **must be checked by a native Cebuano speaker** on the team before the demo, especially farming terms.

## Language codes
| Stored in `users.language` | i18next code |
|---|---|
| `English` | `en` |
| `Cebu-Bisaya` | `ceb` |

Guests: keep the choice from the first-launch language screen in local storage (expo-sqlite or AsyncStorage) and sync it to `users.language` after sign-up.

## App setup (react-i18next)
```ts
import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import en from './en.json';
import ceb from './ceb.json';

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ceb: { translation: ceb } },
  lng: 'en',               // replace with the user's saved language
  fallbackLng: 'en',
  supportedLngs: ['en', 'ceb'],
  interpolation: { escapeValue: false },
});
export default i18n;
```
Use as `t('myCrops.removeConfirm')`, `t('push.harvestToday', { crop })`.
Plurals: keys with `_one` / `_other` plus a plain fallback key (some phones have no plural rules for `ceb`; Cebuano uses the same form for both).

## What is NOT in these files
- Crop names and descriptions: from the database (`name_english`, `name_cebuano`, `description_english`, `description_cebuano`, `local_names`). Show `name_cebuano` when the language is `ceb`.
- AI planting plans: always English (`plan_language = 'English'`); show `ai.englishOnly` under the plan in Cebuano mode.
- Terms of Service, Privacy Policy, FAQs: long texts, to be written by the team in both languages.

## Backend (Python) use for push and SMS
Load the same two JSON files in FastAPI (copy them to `backend/i18n/`), pick the file by the user's language, then fill `{{name}}` placeholders:
```python
import json, re
T = {l: json.load(open(f"i18n/{l}.json", encoding="utf-8")) for l in ("en", "ceb")}
def tr(lang, key, **kw):
    node = T[lang]
    for part in key.split('.'):
        node = node[part]
    return re.sub(r"{{(\w+)}}", lambda m: str(kw[m.group(1)]), node)
```
- Push texts: `push.*`. SMS texts: `sms.*` (they already end with the stop line).
- Every SMS must stay **under 160 characters**. With long crop and place names the longest template is about 136 characters; if a filled message is 160 or more, send `sms.tooLong` instead.
- The STOP keyword stays **"STOP"** in both languages, because `handleStopReply()` matches that exact word. Also accept lowercase `stop`.
- Weather level words (`weather.level.*`, `weather.result.*`, `weather.advice.*`, `weather.planting.*`) are used inside push and SMS texts; translate them first with `tr()` and pass them in as `result` / `advice`.
