# 🚨 Scope Creep vs. Real Progress

You’re mid‑`auth.py`, haven’t even hit your first endpoint through Swagger yet, and suddenly jumped to Play Store deployment, push notifications, social graph features, and cloud infra — comparing yourself to Netflix and Instagram.  

That’s not a **stack decision**. That’s **scope creep at 100x**.  
It’s the same pattern as the ten‑app Zoho shortlist: the instinct to want the *whole* mountain the moment you’re standing at base camp. Notice this — it usually means you’re avoiding the boring next step (writing two endpoints) by fantasizing about the exciting future step (shipping an app with millions of users).

---

## ❌ The Category Error

**Netflix, Instagram, YouTube are not “a stack.”**  
They’re hundreds of engineers, years of work, and infrastructure budgets you don’t have.  

Wanting your habit tracker to “become that” isn’t ambition — it’s a category error.  
Right now, your habit tracker has **one user (you)** doing four workouts and two runs a week. It does not need:

- A social graph  
- Push notification infra  
- Play Store distribution  

Adding those before the core app works = scaffolding around a house with no walls.

---

## ✅ What “Real” Means *Now*

- **Lawful/compliant** → You’re not collecting anyone’s data but your own. Premature concern.  
- **Authentication** → You’re already building this (`auth.py`). A hashed password + session token is “real” authentication.  
- **Cloud database** → This is **Phase 6** in the plan: SQLite → Postgres, *after* the app works locally.  
- **Play Store** → Streamlit/FastAPI don’t compile to Android. A mobile app (React Native/Flutter) is a separate project, months away.  
- **Notifications/social features** → For future users. You don’t have them yet. Building for imagined users = idea‑hopping.

---

## 📝 The Correct Move for Ambition

Don’t build it now. **Write it down.**  
Create a file in your repo:

```bash
touch FUTURE_IDEAS.md
```

---

## Deferred V2 Logic Items

- **`MVD -> LOSS -> MVD` behavioral decay-pattern detector**: Explicitly deferred to v2 (per ADR-0002). V1 enforces only the rolling 4-calendar-day `LOSS` reset, the 3-consecutive-calendar-day `MVD` reset, and the independent weekly hard cap of 2 MVDs per Monday–Sunday calendar week.

