**Step 3 close calls (lead-time rows, timeline 30/90), formula against block model; windows in blocks (300 = 1 hour, 7,200 = 1 day)**

| policy | C_H | demand | W | base formula | base model | dyn formula | dyn model | Δ formula | Δ refined | set by (formula) | set by (refined) | base ratio model/formula | dyn ratio model/formula | meets 1 hour: formula → refined | meets 1 day: formula → refined |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| gas only | low | low | 300 | 199 | 274 | – | – | 199 | 274 | lockout_base_fee | lockout_base_fee | 1.37 | – | yes → yes | yes → yes |
| gas only | low | low | 500 | 344 | 462 | – | – | 344 | 462 | lockout_base_fee | lockout_base_fee | 1.34 | – | no → no | yes → yes |
| gas only | low | low | 700 | 488 | 649 | – | – | 488 | 649 | lockout_base_fee | lockout_base_fee | 1.33 | – | no → no | yes → yes |
| gas only | low | central | 300 | 200 | 331 | – | – | 200 | 331 | lockout_base_fee | lockout_base_fee | 1.65 | – | yes → no | yes → yes |
| gas only | low | central | 500 | 344 | 552 | – | – | 344 | 552 | lockout_base_fee | lockout_base_fee | 1.6 | – | no → no | yes → yes |
| gas only | low | central | 700 | 488 | 773 | – | – | 488 | 773 | lockout_base_fee | lockout_base_fee | 1.58 | – | no → no | yes → yes |
| gas only | low | high | 300 | 200 | 532 | – | – | 200 | 532 | lockout_base_fee | lockout_base_fee | 2.65 | – | yes → no | yes → yes |
| gas only | low | high | 500 | 345 | 875 | – | – | 345 | 875 | lockout_base_fee | lockout_base_fee | 2.54 | – | no → no | yes → yes |
| gas only | low | high | 700 | 489 | 1.22e+03 | – | – | 489 | 1.22e+03 | lockout_base_fee | lockout_base_fee | 2.49 | – | no → no | yes → yes |
| gas only | central | low | 3e+03 | 200 | 242 | – | – | 200 | 242 | lockout_base_fee | lockout_base_fee | 1.21 | – | yes → yes | yes → yes |
| gas only | central | low | 4e+03 | 272 | 327 | – | – | 272 | 327 | lockout_base_fee | lockout_base_fee | 1.2 | – | yes → no | yes → yes |
| gas only | central | low | 5e+03 | 344 | 411 | – | – | 344 | 411 | lockout_base_fee | lockout_base_fee | 1.2 | – | no → no | yes → yes |
| gas only | central | central | 3e+03 | 199 | 270 | – | – | 199 | 270 | lockout_base_fee | lockout_base_fee | 1.36 | – | yes → yes | yes → yes |
| gas only | central | central | 4e+03 | 271 | 362 | – | – | 271 | 362 | lockout_base_fee | lockout_base_fee | 1.34 | – | yes → no | yes → yes |
| gas only | central | central | 5e+03 | 343 | 455 | – | – | 343 | 455 | lockout_base_fee | lockout_base_fee | 1.33 | – | no → no | yes → yes |
| gas only | central | high | 3e+03 | 199 | 343 | – | – | 199 | 343 | lockout_base_fee | lockout_base_fee | 1.72 | – | yes → no | yes → yes |
| gas only | central | high | 4e+03 | 271 | 457 | – | – | 271 | 457 | lockout_base_fee | lockout_base_fee | 1.69 | – | yes → no | yes → yes |
| gas only | central | high | 5e+03 | 343 | 571 | – | – | 343 | 571 | lockout_base_fee | lockout_base_fee | 1.66 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | low | 200 | 184 | 259 | – | – | 184 | 259 | lockout_base_fee | lockout_base_fee | 1.41 | – | yes → yes | yes → yes |
| constant 0.0005 ETH | low | low | 300 | 284 | 392 | – | – | 284 | 392 | lockout_base_fee | lockout_base_fee | 1.38 | – | yes → no | yes → yes |
| constant 0.0005 ETH | low | low | 500 | 484 | 658 | – | – | 484 | 658 | lockout_base_fee | lockout_base_fee | 1.36 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | low | 4e+03 | 3.99e+03 | 5.31e+03 | – | – | 3.99e+03 | 5.31e+03 | lockout_base_fee | lockout_base_fee | 1.33 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | low | 5e+03 | 4.99e+03 | 6.64e+03 | – | – | 4.99e+03 | 6.64e+03 | lockout_base_fee | lockout_base_fee | 1.33 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | central | 200 | 184 | 318 | – | – | 184 | 318 | lockout_base_fee | lockout_base_fee | 1.72 | – | yes → no | yes → yes |
| constant 0.0005 ETH | low | central | 300 | 284 | 477 | – | – | 284 | 477 | lockout_base_fee | lockout_base_fee | 1.68 | – | yes → no | yes → yes |
| constant 0.0005 ETH | low | central | 500 | 485 | 795 | – | – | 485 | 795 | lockout_base_fee | lockout_base_fee | 1.64 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | central | 4e+03 | 3.99e+03 | 6.36e+03 | – | – | 3.99e+03 | 6.36e+03 | lockout_base_fee | lockout_base_fee | 1.59 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | central | 5e+03 | 4.99e+03 | 7.95e+03 | – | – | 4.99e+03 | 7.95e+03 | lockout_base_fee | lockout_base_fee | 1.59 | – | no → no | yes → no |
| constant 0.0005 ETH | low | high | 200 | 185 | 544 | – | – | 185 | 544 | lockout_base_fee | lockout_base_fee | 2.94 | – | yes → no | yes → yes |
| constant 0.0005 ETH | low | high | 300 | 285 | 805 | – | – | 285 | 805 | lockout_base_fee | lockout_base_fee | 2.82 | – | yes → no | yes → yes |
| constant 0.0005 ETH | low | high | 500 | 485 | 1.33e+03 | – | – | 485 | 1.33e+03 | lockout_base_fee | lockout_base_fee | 2.74 | – | no → no | yes → yes |
| constant 0.0005 ETH | low | high | 4e+03 | 3.99e+03 | 1.05e+04 | – | – | 3.99e+03 | 1.05e+04 | lockout_base_fee | lockout_base_fee | 2.63 | – | no → no | yes → no |
| constant 0.0005 ETH | low | high | 5e+03 | 4.99e+03 | 1.31e+04 | – | – | 4.99e+03 | 1.31e+04 | lockout_base_fee | lockout_base_fee | 2.62 | – | no → no | yes → no |
| constant 0.0005 ETH | central | low | 3e+03 | 214 | 260 | – | – | 214 | 260 | lockout_base_fee | lockout_base_fee | 1.21 | – | yes → yes | yes → yes |
| constant 0.0005 ETH | central | low | 4e+03 | 291 | 350 | – | – | 291 | 350 | lockout_base_fee | lockout_base_fee | 1.2 | – | yes → no | yes → yes |
| constant 0.0005 ETH | central | low | 5e+03 | 368 | 441 | – | – | 368 | 441 | lockout_base_fee | lockout_base_fee | 1.2 | – | no → no | yes → yes |
| constant 0.0005 ETH | central | central | 3e+03 | 214 | 290 | – | – | 214 | 290 | lockout_base_fee | lockout_base_fee | 1.35 | – | yes → yes | yes → yes |
| constant 0.0005 ETH | central | central | 4e+03 | 291 | 389 | – | – | 291 | 389 | lockout_base_fee | lockout_base_fee | 1.34 | – | yes → no | yes → yes |
| constant 0.0005 ETH | central | central | 5e+03 | 368 | 488 | – | – | 368 | 488 | lockout_base_fee | lockout_base_fee | 1.33 | – | no → no | yes → yes |
| constant 0.0005 ETH | central | high | 3e+03 | 214 | 370 | – | – | 214 | 370 | lockout_base_fee | lockout_base_fee | 1.73 | – | yes → no | yes → yes |
| constant 0.0005 ETH | central | high | 4e+03 | 291 | 493 | – | – | 291 | 493 | lockout_base_fee | lockout_base_fee | 1.69 | – | yes → no | yes → yes |
| constant 0.0005 ETH | central | high | 5e+03 | 368 | 616 | – | – | 368 | 616 | lockout_base_fee | lockout_base_fee | 1.67 | – | no → no | yes → yes |
| EIP-8483 | low | low | 200 | 144 | 202 | 198 | 195 | 198 | 202 | lockout_dynamic_fee | lockout_base_fee | 1.41 | 0.985 | yes → yes | yes → yes |
| EIP-8483 | low | low | 300 | 224 | 308 | 296 | 292 | 296 | 308 | lockout_dynamic_fee | lockout_base_fee | 1.37 | 0.985 | yes → no | yes → yes |
| EIP-8483 | low | low | 500 | 384 | 518 | 494 | 484 | 494 | 518 | lockout_dynamic_fee | lockout_base_fee | 1.35 | 0.98 | no → no | yes → yes |
| EIP-8483 | low | low | 700 | 545 | 728 | 692 | 681 | 692 | 728 | lockout_dynamic_fee | lockout_base_fee | 1.34 | 0.985 | no → no | yes → yes |
| EIP-8483 | low | low | 4e+03 | 3.19e+03 | 4.2e+03 | 3.95e+03 | 3.89e+03 | 3.95e+03 | 4.2e+03 | lockout_dynamic_fee | lockout_base_fee | 1.31 | 0.984 | no → no | yes → yes |
| EIP-8483 | low | low | 5e+03 | 3.99e+03 | 5.25e+03 | 4.94e+03 | 4.86e+03 | 4.94e+03 | 5.25e+03 | lockout_dynamic_fee | lockout_base_fee | 1.31 | 0.984 | no → no | yes → yes |
| EIP-8483 | low | central | 150 | 104 | 185 | 176 | 147 | 176 | 185 | lockout_dynamic_fee | lockout_base_fee | 1.78 | 0.835 | yes → yes | yes → yes |
| EIP-8483 | low | central | 200 | 144 | 248 | 234 | 208 | 234 | 248 | lockout_dynamic_fee | lockout_base_fee | 1.72 | 0.89 | yes → yes | yes → yes |
| EIP-8483 | low | central | 300 | 224 | 373 | 351 | 337 | 351 | 373 | lockout_dynamic_fee | lockout_base_fee | 1.66 | 0.96 | no → no | yes → yes |
| EIP-8483 | low | central | 500 | 385 | 622 | 585 | 587 | 585 | 622 | lockout_dynamic_fee | lockout_base_fee | 1.62 | 1 | no → no | yes → yes |
| EIP-8483 | low | central | 700 | 545 | 870 | 819 | 835 | 819 | 870 | lockout_dynamic_fee | lockout_base_fee | 1.6 | 1.02 | no → no | yes → yes |
| EIP-8483 | low | central | 4e+03 | 3.19e+03 | 4.97e+03 | 4.68e+03 | 4.93e+03 | 4.68e+03 | 4.97e+03 | lockout_dynamic_fee | lockout_base_fee | 1.56 | 1.05 | no → no | yes → yes |
| EIP-8483 | low | central | 5e+03 | 3.99e+03 | 6.22e+03 | 5.85e+03 | 6.17e+03 | 5.85e+03 | 6.22e+03 | lockout_dynamic_fee | lockout_base_fee | 1.56 | 1.05 | no → no | yes → yes |
| EIP-8483 | low | high | 300 | 225 | 608 | 30.5 | 578 | 225 | 608 | lockout_base_fee | lockout_base_fee | 2.7 | 18.9 | yes → no | yes → yes |
| EIP-8483 | low | high | 500 | 385 | 1e+03 | 50.9 | 969 | 385 | 1e+03 | lockout_base_fee | lockout_base_fee | 2.6 | 19 | no → no | yes → yes |
| EIP-8483 | low | high | 700 | 546 | 1.39e+03 | 71.3 | 1.36e+03 | 546 | 1.39e+03 | lockout_base_fee | lockout_base_fee | 2.55 | 19.1 | no → no | yes → yes |
| EIP-8483 | low | high | 5e+03 | 3.99e+03 | 9.84e+03 | 509 | 9.76e+03 | 3.99e+03 | 9.84e+03 | lockout_base_fee | lockout_base_fee | 2.46 | 19.2 | no → no | yes → no |
| EIP-8483 | central | low | 2e+03 | 144 | 178 | 194 | 185 | 194 | 185 | lockout_dynamic_fee | lockout_dynamic_fee | 1.23 | 0.952 | yes → yes | yes → yes |
| EIP-8483 | central | low | 3e+03 | 224 | 272 | 292 | 278 | 292 | 278 | lockout_dynamic_fee | lockout_dynamic_fee | 1.21 | 0.952 | yes → yes | yes → yes |
| EIP-8483 | central | low | 4e+03 | 304 | 367 | 389 | 370 | 389 | 370 | lockout_dynamic_fee | lockout_dynamic_fee | 1.2 | 0.952 | no → no | yes → yes |
| EIP-8483 | central | low | 5e+03 | 384 | 461 | 486 | 466 | 486 | 466 | lockout_dynamic_fee | lockout_dynamic_fee | 1.2 | 0.959 | no → no | yes → yes |
| EIP-8483 | central | central | 2e+03 | 143 | 199 | 193 | 189 | 193 | 199 | lockout_dynamic_fee | lockout_base_fee | 1.39 | 0.981 | yes → yes | yes → yes |
| EIP-8483 | central | central | 3e+03 | 223 | 303 | 289 | 288 | 289 | 303 | lockout_dynamic_fee | lockout_base_fee | 1.36 | 0.994 | yes → no | yes → yes |
| EIP-8483 | central | central | 4e+03 | 304 | 407 | 386 | 386 | 386 | 407 | lockout_dynamic_fee | lockout_base_fee | 1.34 | 1 | no → no | yes → yes |
| EIP-8483 | central | central | 5e+03 | 384 | 511 | 482 | 485 | 482 | 511 | lockout_dynamic_fee | lockout_base_fee | 1.33 | 1.01 | no → no | yes → yes |
| EIP-8483 | central | high | 1.5e+03 | 104 | 193 | 153 | 171 | 153 | 193 | lockout_dynamic_fee | lockout_base_fee | 1.86 | 1.12 | yes → yes | yes → yes |
| EIP-8483 | central | high | 2e+03 | 144 | 258 | 204 | 238 | 204 | 258 | lockout_dynamic_fee | lockout_base_fee | 1.8 | 1.17 | yes → yes | yes → yes |
| EIP-8483 | central | high | 3e+03 | 224 | 387 | 305 | 368 | 305 | 387 | lockout_dynamic_fee | lockout_base_fee | 1.73 | 1.2 | no → no | yes → yes |
| EIP-8483 | central | high | 4e+03 | 304 | 516 | 407 | 496 | 407 | 516 | lockout_dynamic_fee | lockout_base_fee | 1.7 | 1.22 | no → no | yes → yes |
| EIP-8483 | central | high | 5e+03 | 384 | 644 | 509 | 625 | 509 | 644 | lockout_dynamic_fee | lockout_base_fee | 1.68 | 1.23 | no → no | yes → yes |

Close calls are the rows window.close_calls lists for the three policies. Every base-fee lockout row is longer in the model than in the formula (ratio column). 'meets' compares Δ with the 1-hour and 1-day targets before and after refinement.
