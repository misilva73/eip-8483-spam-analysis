---
marp: true
theme: default
size: 16:9
paginate: true
math: mathjax
title: "EIP-8483 queue spam: comparing fee designs"
style: |
  section { font-family: "Inter", "Helvetica Neue", Arial, sans-serif; font-size: 27px; color: #1f2933; padding: 50px 64px; }
  h1 { font-size: 46px; color: #1a4fa0; margin-bottom: 0.3em; }
  h2 { font-size: 38px; color: #1a4fa0; margin-bottom: 0.4em; }
  strong { color: #d9480f; }
  .hl { color: #d9480f; font-weight: 700; }
  .ok { color: #0b8a6a; font-weight: 700; }
  .muted { color: #6b7280; font-size: 0.8em; }
  .small { font-size: 0.78em; }
  .big { font-size: 1.9em; font-weight: 800; color: #1a4fa0; line-height: 1.2; }
  .columns { display: grid; grid-template-columns: 1fr 1fr; gap: 1.2em; align-items: center; }
  .columns3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1em; }
  .card { background: #f3f6fb; border-radius: 12px; padding: 0.5em 0.9em; }
  .card.new { background: #fff4e6; border: 2px solid #d9480f; }
  table { font-size: 0.72em; margin: 0 auto; }
  th { background: #1a4fa0; color: white; }
  img:not(.emoji) { display: block; margin: 0 auto; }
  img.emoji { display: inline; height: 1em; vertical-align: -0.1em; }
  section.lead { background: #1a4fa0; color: white; justify-content: center; }
  section.lead h1, section.lead h2, section.lead strong { color: white; }
  section.lead p { color: #dbe6f7; }
  section.lead .big { color: white; }
  .wide { grid-template-columns: 1.3fr 1fr; }
  section::after { color: #9aa5b1; }
---

<!-- _class: lead -->
<!-- _paginate: false -->

# EIP-8483 queue spam: comparing fee designs

<br>

### Maria Silva, Dec 18th

---

<!-- _class: lead -->

# 1 · Setup 🧪

---

## ⏳ Exposure window $\Delta(W)$

![w:1100](figures/exposure_window.png)

✅ Register **more than $\Delta(W)$ before the deadline** → processed in time, **whatever any attack we tested with budget $W$ does**

🧭 **Lead time** = how early validators must register = $\Delta(W)$ · e.g. today vs 100k ETH: register **≥ 7d12h** before the deadline

---

## ⚔️ Two ways to delay a validator

![h:520](figures/slides/two_levers.png)

---

## 📋 The attacker's playbook

![h:500](figures/slides/spam_prep.png)

---

## 🏆 Which attack wins?

- 💰 **Constant fee & gas only** → 🧱 **rebuild**: steady spam at the gas target, the base fee never rises
- 📈 **Dynamic fee** → 🔒 **lockout**: spam becomes unaffordable fast

<br>

<p class="hl">Consolidation spam is so cheap that only the dynamic fee stops the attacker from spamming.</p>

---

<!-- _class: lead -->

# 2 · Scenarios & inputs 🧪

---

## 🧪 Inputs

<div class="columns">
<div class="small">

- 📅 **30 d** deployment → activation, **90 d** activation → deadline
- 👥 **1,000,000** validators, half pre-register
- 💰 Attacker budget **10k → 1M ETH** (≈ 1 % of supply)
- 🌐 Demand **low / central / high** — Glamsterdam fee-market sim at **200M gas**, elasticity **0.2**
- ⚖️ Policies: **constant 0.0005 ETH (EIP)** · **gas only** · **dynamic fee**

</div>
<div>

| $C_H$ (willing to pay) | Who |
| --- | --- |
| 0.03 ETH | 32 ETH validator, today's queues |
| **0.06 ETH** (central) | 32 ETH validator, 20,000 ejected re-enter at once |
| 0.8 ETH | mean `0x02` validator (790 ETH), today's queues |

</div>
</div>

---

## 📊 Baseline: lead time vs attacker budget

![w:1080](figures/delta_vs_budget.png)

<div class="small">

- ✅ **Constant fee** holds up to 100k ETH (18h14min → 7d12h)
- 🔀 Above that it **converges with gas only**: prepared spam, not the fee, sets the window
- 🥇 **Dynamic fee** shortest, except for 0.03 ETH validators vs the largest attackers (≈ 3 weeks, same as constant fee)

</div>

---

<!-- _class: lead -->

# 3 · The proposal 🛡️

<div class="big">📅 14 days pre-registration<br>💸 0.003 ETH constant fee</div>

<br>

instead of 30 days + 0.0005 ETH

---

## ✂️ Why shorter pre-registration?

<div class="columns" style="grid-template-columns: 1.4fr 1fr;">
<div>

![w:640](figures/slides/pre_reg_effect.png)

</div>
<div class="small">

- 📦 Each day of preparation adds **~8.5 h** of drain (at 0.016 gwei) … up to **almost a full day**
- ✂️ 30 → 14 days **roughly halves** the window vs 1M ETH ($C_H$ = 0.06, EIP fee: **20d17h → 11d5h**)
- ⚠️ Below 14 days: no further gain for 0.03 ETH validators (lockout over honest records needs no prep)
- 💸 Early registrants pay a higher pre-activation base fee

</div>
</div>

---

## 🧮 How we derived the fee

<div class="columns">
<div class="small">

- ⬆️ fee → 💸 spam more expensive → window ⬇️
- ⬆️ fee → 🔒 lockout cheaper → window ⬆️
- ➡️ **U-shaped** curve; optimum ≈ **$C_H$ / 10**
- 🎯 Pick it for the **least-paying** validators ($C_H$ = 0.03), the most exposed to lockouts

</div>
<div>

![w:580](figures/slides/fee_choice.png)

<p class="muted">C_H = 0.03 ETH, 14 days pre-registration, central demand</p>

</div>
</div>

---

## ⏱️ Lead times: proposed vs current

<div class="columns wide">
<div>

![w:680](figures/slides/lead_times.png)

</div>
<div>

| $C_H$ | Policy | 100k ETH | 1M ETH |
| --- | --- | ---: | ---: |
| 0.03 | current | 7d12h | 22d20h |
| | **proposed** | **1d17h** | **17d7h** |
| 0.06 | current | 7d12h | 20d17h |
| | **proposed** | **1d10h** | **10d16h** |
| 0.8 | current | 7d12h | 16d18h |
| | **proposed** | **1d10h** | **7d23h** |

</div>
</div>

<p class="muted">Chart: C_H = 0.06 ETH. Central demand. Current = 0.0005 ETH + 30 d; proposed = 0.003 ETH + 14 d. Full table in appendix.</p>

---

## ✅ Decision + discussion

<br>

<div class="card new">

- Can we make pre-registration take **14 days** or less?
- Can we set the fee to **0.003 ETH**?

</div>

<br>

- ⏱️ ≤ 2 days of lead time vs 100k ETH for every validator, central demand (today: 7d12h)
- 🧾 Costs honest validators ~3,000 ETH instead of ~500

---

<!-- _class: lead -->

# Appendix 📎

---

## 📎 Pre-registration time at 0.003 ETH vs 1M ETH ($C_H$ = 0.06 ETH)

| Demand | 7 d | 14 d | 21 d | 30 d | 45 d | 60 d |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Low | 7d5h | 11d8h | 12d13h | 15d6h | 15d8h | 15d8h |
| **Central** | 7d20h | **10d15h** | 12d11h | 13d14h | 14d3h | 14d3h |
| High | 9d10h | 9d10h | 11d15h | 12d3h | 12d9h | 12d9h |

- 🛡️ Up to 100k ETH the window doesn't matter: the fee caps the spam the attacker can afford, so more preparation time adds nothing
- 🔒 Validators willing to pay 0.03 ETH gain nothing from a shorter window: a plain lockout, which needs no preparation, sets their lead time (17d6h vs 1M ETH)

---

## 📎 Lead times, baseline (30 d, central demand)

| $C_H$ | Policy | 10,000 ETH | 100,000 ETH | 500,000 ETH | 1,000,000 ETH |
| --- | --- | ---: | ---: | ---: | ---: |
| 0.03 ETH | Constant fee (EIP) | 18h14min | 7d12h | 18d23h | 22d20h |
| | Gas only | 13d12h | 17d2h | 22d20h | 24d0h |
| | Dynamic fee | 5h24min | 2d6h | 11d7h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | **18h14min** | **7d12h** | **15d11h** | **20d17h** |
| | Gas only | 13d12h | 17d2h | 20d6h | 22d20h |
| | Dynamic fee | 2h34min | 1d2h | 5d10h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 18h14min | 7d12h | 15d11h | 16d18h |
| | Gas only | 13d12h | 17d2h | 18d23h | 20d1h |
| | Dynamic fee | 8min | 1h43min | 8h45min | 17h32min |

---

## 📎 Proposed policy (14 d, 0.003 ETH)

![w:1150](figures/slides/lead_times_all.png)

---

## 📎 Pre-registration time vs 1M ETH (central demand)

| $C_H$ | Policy | 7 d | 14 d | 21 d | 30 d | 45 d | 60 d |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.03 ETH | Constant fee (EIP) | 15d18h | 15d18h | 16d19h | 22d20h | 32d8h | 37d21h |
| | Gas only | 15d2h | 15d2h | 16d19h | 24d0h | 34d6h | 45d16h |
| | Dynamic fee | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h | 22d14h |
| **0.06 ETH** | **Constant fee (EIP)** | 7d12h | 11d5h | 16d0h | **20d17h** | 23d23h | 30d22h |
| | Gas only | 7d6h | 11d16h | 16d19h | 22d20h | 32d8h | 40d13h |
| | Dynamic fee | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h | 10d20h |
| 0.8 ETH | Constant fee (EIP) | 4d7h | 8d7h | 12d1h | 16d18h | 23d23h | 30d22h |
| | Gas only | 5d1h | 9d18h | 14d2h | 20d1h | 29d12h | 37d22h |
| | Dynamic fee | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min | 17h32min |

---

## 📎 Pre-registration time vs 1M ETH

![w:1100](figures/pre_registration.png)

---


## 📎 Lead time vs constant fee

![h:540](figures/delta_vs_fee.png)

---

## 📎 Which attack sets the window

![w:1150](figures/attack_map.png)

<p class="muted">B burst · R rebuild · L lockout · LS lockout with spam. Rows: C_H × demand; columns: attacker budget.</p>
