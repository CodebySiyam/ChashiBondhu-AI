# 0007: UI-2 one login, one sign-up, phone numbers in any format

Status: implemented and tested offline. Not deployed yet.

- **Header:** visitors see one **লগইন** button. The old dropdown with four login and sign-up choices is gone. The phone menu and footer keep one login link and the sign-up links. The **Demo** button comes in UI-5, together with the demo pages, so no dead link goes live.
- **Login page `/login`:** one page with the কৃষক / ক্রেতা tabs. Farmers use their phone number, customers their email. Below the form is a "নতুন অ্যাকাউন্ট খুলুন" button for the same role. The duplicate switch links and the badge were removed.
- **Sign-up page `/register?as=farmer|customer`:** one page with the same tabs. `/register/customer` still works and opens the customer side. Each role still posts to its own route with the same server checks.
  - **Farmer:** only name, phone and password are required. Area is an optional section. Land and crops sit in a folded "চাষের তথ্য (ইচ্ছামতো)" section, and the dashboard already asks for them later (progressive onboarding).
  - **Customer:** customer fields only, with no land or crops.
  - **Layout:** help text sits under the whole row and is linked with `aria-describedby`, so the two inputs of a row always line up. On phones the tall green panel is hidden and the form comes first.
- **Phone numbers (`web/phone.py`):** accepts 017…, +88017…, 88017…, 0088017…, 17… (the 0 left out), Bangla digits, spaces, dashes, dots and brackets. Everything is stored as E.164 `+8801XXXXXXXXX`, checked on the server, with one clear message. A well-formed number is **not** a verified number; that needs an SMS code (OTP) later.
- **Unchanged on purpose:** the minimum password length stays 6 (`passwords.MIN_LENGTH`, an earlier decision for PIN-like farmer passwords). The PDF suggests 8; that is your call. There is no Terms/Privacy consent box, because those pages do not exist yet (PDF task #7, needs legal text).
