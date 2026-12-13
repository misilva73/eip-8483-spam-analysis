**Dynamic-fee lockout (EIP-8483): static equilibrium of step 3 against the block model**

| demand | C_H (ETH) | B_hold static (gwei) | B_hold model, settled (gwei) | X* static | X model, settled | registrations per block, settled | hold static (ETH/block) | hold model, settled (ETH/block) | ramp model (ETH) | Δ at 5,000 ETH, formula (blocks) | Δ at 5,000 ETH, model (blocks) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| low | 0.002 | 1.471 | 1.734 | 597 | 597 | 512 | 1.012 | 1.029 | 0.03315 | 4,941 | 4,861 |
| low | 0.02 | 1.471 | 1.734 | 638 | 638 | 512 | 10.29 | 10.3 | 0.3483 | 486.1 | 466.1 |
| low | 0.2 | 1.471 | 1.734 | 678 | 678 | 512 | 107.2 | 107.3 | 3.454 | 46.59 | 46.64 |
| central | 0.002 | 11.38 | 12.47 | 558 | 0 | 494.7 | 0.8542 | 0.8067 | 0.7602 | 5,853 | 6,165 |
| central | 0.02 | 11.38 | 17.58 | 637 | 636 | 512 | 10.37 | 10.23 | 1.102 | 482.2 | 485.2 |
| central | 0.2 | 11.38 | 17.58 | 678 | 677 | 512 | 107.9 | 102.2 | 4.232 | 46.31 | 46.63 |
| high | 0.002 | 146.7 | 12.47 | 0 | 0 | 313.2 | 9.824 | 0.5116 | 0.813 | 509 | 9,764 |
| high | 0.02 | 146.7 | 124.9 | 0 | 0 | 478 | 9.824 | 7.809 | 1.156 | 509 | 624.6 |
| high | 0.2 | 146.7 | 234.1 | 676 | 674 | 512 | 105.1 | 100.4 | 4.289 | 47.56 | 46.51 |

Static: 512 attacker registrations per block and B_hold where settled demand plus 66.8M fills the target. Model: each block the attacker submits the fewest registrations that keep an honest registration in the next block above C_H; where the attacker's own gas lifts the base fee enough, it lets the excess X fall (to 0 at C_H = 0.002 ETH and in the high case), so the lockout runs on the base fee with fewer than 512 registrations. Settled registrations per block are inferred from the settled burn.
