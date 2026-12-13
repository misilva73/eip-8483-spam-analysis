**Close calls for step 4: formula result within a factor of about 2 (2.1 for pre-activation) of a threshold (three policies; lead-time rows shown for timeline 30/90, they are identical for the others)**

| kind | policy | F_const_eth | attack | threshold | C_H | demand | timeline | W_min | W_max | ratio_min | ratio_max | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 day | low | central | 30/90 | 4e+03 | 5e+03 | 0.554 | 0.693 | 2 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 day | low | high | 30/90 | 4e+03 | 5e+03 | 0.554 | 0.693 | 2 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 day | low | low | 30/90 | 4e+03 | 5e+03 | 0.554 | 0.693 | 2 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | central | central | 30/90 | 3e+03 | 5e+03 | 0.714 | 1.23 | 3 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | central | high | 30/90 | 3e+03 | 5e+03 | 0.715 | 1.23 | 3 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | central | low | 30/90 | 3e+03 | 5e+03 | 0.713 | 1.23 | 3 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | low | central | 30/90 | 200 | 500 | 0.614 | 1.62 | 3 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | low | high | 30/90 | 200 | 500 | 0.616 | 1.62 | 3 |
| lead_time_target | constant | 0.0005 | lockout_base_fee | 1 hour | low | low | 30/90 | 200 | 500 | 0.613 | 1.61 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 day | low | central | 30/90 | 5e+03 | 5e+03 | 0.555 | 0.555 | 1 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 day | low | high | 30/90 | 5e+03 | 5e+03 | 0.555 | 0.555 | 1 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 day | low | low | 30/90 | 5e+03 | 5e+03 | 0.555 | 0.555 | 1 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | central | central | 30/90 | 3e+03 | 5e+03 | 0.745 | 1.28 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | central | high | 30/90 | 3e+03 | 5e+03 | 0.746 | 1.28 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | central | low | 30/90 | 3e+03 | 5e+03 | 0.747 | 1.28 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | low | central | 30/90 | 300 | 700 | 0.748 | 1.82 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | low | high | 30/90 | 300 | 700 | 0.75 | 1.82 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_base_fee | 1 hour | low | low | 30/90 | 300 | 700 | 0.747 | 1.82 | 3 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 day | low | central | 30/90 | 4e+03 | 5e+03 | 0.65 | 0.813 | 2 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 day | low | low | 30/90 | 4e+03 | 5e+03 | 0.549 | 0.686 | 2 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 hour | central | central | 30/90 | 2e+03 | 5e+03 | 0.643 | 1.61 | 4 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 hour | central | high | 30/90 | 1.5e+03 | 5e+03 | 0.509 | 1.7 | 5 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 hour | central | low | 30/90 | 2e+03 | 5e+03 | 0.648 | 1.62 | 4 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 hour | low | central | 30/90 | 150 | 500 | 0.585 | 1.95 | 4 |
| lead_time_target | eip8483 | dynamic | lockout_dynamic_fee | 1 hour | low | low | 30/90 | 200 | 500 | 0.659 | 1.65 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | central | central | 30/90 | 3e+03 | 5e+03 | 0.663 | 1.14 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | central | high | 30/90 | 3e+03 | 5e+03 | 0.664 | 1.14 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | central | low | 30/90 | 3e+03 | 5e+03 | 0.666 | 1.15 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | low | central | 30/90 | 300 | 700 | 0.666 | 1.63 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | low | high | 30/90 | 300 | 700 | 0.668 | 1.63 | 3 |
| lead_time_target | gas_only | 0 | lockout_base_fee | 1 hour | low | low | 30/90 | 300 | 700 | 0.665 | 1.63 | 3 |
| pre_activation_space | constant | 0.0005 | pre_activation | activation-to-deadline drain | any | central | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | constant | 0.0005 | pre_activation | activation-to-deadline drain | any | high | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | constant | 0.0005 | pre_activation | activation-to-deadline drain | any | low | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | eip8483 | dynamic | pre_activation | activation-to-deadline drain | any | central | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | eip8483 | dynamic | pre_activation | activation-to-deadline drain | any | high | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | eip8483 | dynamic | pre_activation | activation-to-deadline drain | any | low | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | gas_only | 0 | pre_activation | activation-to-deadline drain | any | central | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | gas_only | 0 | pre_activation | activation-to-deadline drain | any | high | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |
| pre_activation_space | gas_only | 0 | pre_activation | activation-to-deadline drain | any | low | 30/30 | 100 | 5e+03 | 2.01 | 2.01 | 12 |

ratio = Δ / Δ* (lead time) or required / possible registrations per block (pre-activation). Full list with the F_const grid in results/s3_close_calls.csv. 
