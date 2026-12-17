# Deny Everything: The Cat on the Keyboard

[![make.fun](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![rank](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/himiiiuuu/cat-keyboard-01/rank.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)
[![reward](https://make.fun/badge/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7/himiiiuuu/cat-keyboard-01/reward.svg)](https://make.fun/bounty/u-jackxyz72-deny-everything-the-cat-on-the-keyboard-ffa826e7)

One frame: a ginger cat sits on the keyboard, one paw still planted on
the J/K/L keys, the other raised in denial — "wasn't me." Behind it the
screen glows with the gibberish email it just sent: **To: BOSS — SENT!**

`main.py` (pure Python standard library) renders the picture at 2x,
box-downsamples it, and writes a 1024x1024 PNG to `/output/entry.png`
with a hand-rolled PNG encoder. No dependencies, no assets.

Run locally:

```sh
ENTRY_OUT=entry.png python3 -P -s main.py
```
