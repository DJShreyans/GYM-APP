# Aapka Gym — Staff Guide (1-Page Hinglish Cheat Sheet)

> Yeh app aapke paper register aur diary ki jagah leta hai. **Har kisi ko sirf apna kaam dikhega.**

---

## 1. Login Kaise Karein (Sabke Liye)
1. Phone mein gym ka app link kholein (`Add to Home Screen` karke install kar lein).
2. Apna **10-digit `+91` mobile number** daalein → **OTP bhejein**.
3. **4-digit OTP** daalein → **Login →**.
4. Agar ek hi number par 2 roles hain (e.g. Reception + Trainer), toh jo kaam karna ho woh role chunein.
5. Shift khatam hone par **Profile / More / Settings → Logout karein**.

---

## 2. Reception Guide (`Aaj`, `Fees`, `Renewal`, `More`)
- **`Aaj` (Attendance):**
  - Upar **AAJ AAYE** number hamesha `Morning + Evening` ke barabar hoga.
  - Member gate par QR scan karega toh naam **apne aap** aa jayega (page reload karne ki zaroorat nahi).
  - Personal trainer wale members par **Trainer** pill dikhta hai — upar chip se alag filter karein.
  - **Red Alert (`Gate par plan khatam alert`):** Agar kisi expired member ne gate par scan kiya hai, toh usse yahin dikh kar rok sakte hain aur renew karwa sakte hain.
  - **Manual mark:** Agar member ka phone/location band hai, toh **Manual mark** dabayein → naam search karein → attendance lagayein (aapka naam audit log mein save hota hai).
- **`Fees` (Cash ya UPI Entry):**
  - Naam, phone ya `#member_number` search karein.
  - **Pending due** ho toh `Pending dues jama karein` chunein; naya/renew plan ho toh plan card tap karein (amount & validity apne aap bharti hai).
  - **Part payment** lena ho toh `Abhi jama (₹)` box mein utna amount likhein — baaki due apne aap track hoga.
  - Counter **UPI** ke liye paisa aane ke baad `UPI payment mil gaya ✓` tick karein (Ref number optional hai).
  - **Save + receipt bhejo →** ek baar dabayein (galti se double tap ho jaye toh bhi sirf **1 payment** save hoti hai).
  - **Galat entry ho jaye:** Delete nahi hoti — payment ke saamne **Reverse** dabayein, wajah likhein aur confirm karein.
- **`Renewal`:**
  - `Is hafte` tab mein aaj se 6 din mein khatam hone wale members hain (`Aaj khatam` laal, `Kal`/`2 din` orange, `3–6 din` peela).
  - `Sabko reminder bhejo` dabane par ek-ek karke WhatsApp khulega. Ek member ko **din mein sirf 1 baar** reminder jata hai.
- **`More`:**
  - Naya **walk-in member** yahin add karein (WhatsApp consent tick check karein) → seedha Fees Entry khol lein.

---

## 3. Trainer Guide (`Members`, `Plans`, `Diet`, `Profile`)
- **`Members`:** Sirf aapko assign kiye hue members dikhenge (koi fees ya paisa data nahi dikhta). Member par tap karke **naya weight (kg)** save karein.
- **`Plans`:** Member chunein → muscle group likhein → catalog se ya custom exercise jodein (`Sets × Reps` ya `Sec`) → **Workout save karein →**. Member ko turant apne app mein dikhega.
- **`Diet`:** Protein, Carbs, Fat aur 4 meals (`Breakfast`, `Lunch`, `Snack`, `Dinner`) ke items + kcal bharein. Total kcal apne aap calculate hota hai → **Member ko bhejo →**.

---

## 4. Malik / Owner Guide (`Report`, `Members`, `Fees`, `Settings`)
- **`Report`:** Roz ki **`AAJ KI FEES`** (`Cash + UPI` split), **`Pending ₹`** (tap karne par seedha Fees khulega), **`Aaj aaye`**, **`Naye member`**, **`Renewals`**, aur **Is hafte attendance** chart.
- **`Members → Gayab`:** Active plan wale jo **7+ din se nahi aaye**. Message edit karke **`Sabko ek tap mein bhejo`** se check-in karein. Member gym aate hi list se turant hat jayega.
- **`Members → CSV Import`:** Purane register ki CSV upload karke pehle **Validate & Preview** dekhein, phir valid rows import karein.
- **`Settings`:** Gym ka naam, accent colour, timings, GPS location + radius, **Gate QR print / naya QR**, plan prices, staff accounts, **Trainer Assignment**, aur **Poora data download (JSON)**.

---

## 5. Quick Troubleshooting
- **Camera / Location band hai:** Member ko bole gate par Reception se **Manual mark** karwa le.
- **Offline banner dikhe:** Internet aane ka intezaar karein; offline mode mein payment ya attendance submit na karein.
- **Gate QR koi photo se scan kare:** Location radius check home se scan rokta hai; zaroorat ho toh **Settings → Naya QR generate karein** aur naya print lagayein.
