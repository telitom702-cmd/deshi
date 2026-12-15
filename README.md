# DreamZBotz — Channel Video ID Delivery

## কী কী ফিচার
- Admin Group-এ Channel-এর forwarded video-র reply দিয়ে `/publish` লেখে।
- প্রতিবার জিজ্ঞেস করা হয়: **Yes / No / Cancel**
  - **Yes:** স্বয়ংক্রিয় (ভিডিও থেকে ১০%, ৫০%, ৯০% জায়গার ছবি) অথবা নিজে আপলোড।
  - **No:** Admin নিজে ৩টি ছবি পাঠায়।
  - **Cancel:** ভিডিও পোস্ট হয় না, ছবির প্রক্রিয়াও শুরু হয় না।
- Group-এ যায়: ৩টি ছবির album (প্রথম ছবির ক্যাপশনে ভিডিওর নাম), তার নিচে Video ID ও **Download** বাটন। Group-এ ভিডিও যায় না।
- Download বাটনে চাপলে ইউজার বটে ভিডিও পায়।
- ইউজার ভিডিও নিলে সেটি Bin channel-এ কপি হয়, নিচে আলাদা message-এ ইউজারের ID, নাম ও username।
- **রেফার সিস্টেম (ON/OFF):** চালু থাকলে ইউজারের মেয়াদ না থাকলে ভিডিও পেতে রেফার লাগে। একবার প্রয়োজনীয় রেফার পূর্ণ হলে নির্দিষ্ট দিনের মেয়াদে সব ভিডিও পাওয়া যায়।
- **PROTECT_CONTENT (ON/OFF):** চালু থাকলে ইউজারের পাওয়া ভিডিও ফরওয়ার্ড ও সেভ করা যায় না।
- Restart-safe: চলমান `/publish` সেশন MongoDB-তে থাকে।

## Admin কমান্ড (private chat-এ)
- `/settings` — সেটিংস প্যানেল, এখান থেকে রেফার ও PROTECT অন/অফ।
- `/setrefer N` — প্রতি ভিডিওতে কতজন রেফার লাগবে (ডিফল্ট ১)।
- `/setvalidity N` — রেফারের মেয়াদ কত দিনের (ডিফল্ট ৩০)।
- `/videocount` — মোট Video ID সংখ্যা।

## Environment variables
Render-এ সেট করুন (secret কোডে রাখবেন না):

- `API_ID`, `API_HASH`, `BOT_TOKEN`
- `ADMINS` — admin Telegram user ID, comma বা space দিয়ে
- `DATABASE_URI` — MongoDB URI
- `DATABASE_NAME` — যেমন `DreamZBotzDB`
- `GROUP_ID` — target group ID (সাধারণত `-100` দিয়ে শুরু)
- `CHANNEL_ID` — source channel ID (সাধারণত `-100` দিয়ে শুরু)
- `BIN_CHANNEL_ID` — bin/log channel ID
- `SESSION` (ঐচ্ছিক, ডিফল্ট `DreamZBotz`), `PORT` (ঐচ্ছিক, ডিফল্ট `8080`)

## Render deploy
স্বয়ংক্রিয় স্ক্রিনশটের জন্য ffmpeg লাগে। Dockerfile ব্যবহার করুন: Render-এ service type **Docker** বেছে নিন। Native Python runtime-এ ffmpeg না থাকলে Yes → স্বয়ংক্রিয় ব্যর্থ হবে, তখন admin ম্যানুয়ালি ছবি দিতে পারবে।

## Telegram setup
1. Bot-কে source Channel-এর admin বানান, যাতে message পড়তে পারে।
2. Bot-কে target Group-এর admin বানান, যাতে ছবি ও বাটন পোস্ট করতে পারে।
3. Bot-কে Bin channel-এর admin বানান, যাতে সেখানে কপি ও message পাঠাতে পারে।
4. Group-এ Channel-এর video forward করে সেটির reply-তে `/publish` দিন।
5. User-কে আগে বটে **Start** চাপতে হবে।

## গুরুত্বপূর্ণ নোট
- Forward-এর source hidden থাকলে `/publish` কাজ করবে না।
- Channel-এর মূল message মুছে ফেলবেন না, নইলে ডেলিভারি হবে না।
- Yes/No/Cancel-এর উত্তর না দেওয়া পর্যন্ত বট অপেক্ষা করে।
- Bin channel-এর কপিতে PROTECT_CONTENT প্রযোজ্য নয়।
- ক্রেডেনশিয়াল কখনো public করবেন না।
